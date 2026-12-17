"""D3M13N CAPSULECRAFT signal-server-engine API daemon.

Safeguards (by design, not configuration):
- SIMULATION_ENGINE events always carry connection_verified=False.
- A client cannot self-assert verification: /api/observe only records
  connection_verified=True when the request presents the server-side
  OBSERVE_TOKEN (header X-Observe-Token or X-Capsulecraft-Token;
  CAPSULECRAFT_INGEST_TOKEN is accepted as an env alias). Without a
  configured token,
  observed events are recorded unverified.
- external_actions_enabled is always False; this daemon only records
  and streams events, it never places calls or contacts a carrier.
"""
import asyncio
import hashlib
import hmac
import json
import os
import threading
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from enum import Enum

from fastapi import FastAPI, Header, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

try:
    from api.storage_ledger import PersistentLedger
except ImportError:  # running inside api/ directly
    from storage_ledger import PersistentLedger

STATE_FLOW = [
    ("DIALING", 1.5),
    ("RINGING", 2.0),
    ("CONNECTING", 1.0),
    ("ACTIVE", 6.0),
    ("HOLD", 2.5),
    ("ACTIVE", 4.0),
    ("DISCONNECTED", 1.0),
    ("IDLE", 2.0),
]


class CallState(str, Enum):
    IDLE = "IDLE"
    DIALING = "DIALING"
    RINGING = "RINGING"
    CONNECTING = "CONNECTING"
    ACTIVE = "ACTIVE"
    HOLD = "HOLD"
    DISCONNECTED = "DISCONNECTED"
    FAILED = "FAILED"


class ObservedEvent(BaseModel):
    node_id: str = Field(default="ANDROID-EDGE-01", pattern=r"^[A-Za-z0-9._-]{1,64}$")
    state: CallState
    latency_ms: float = Field(default=0.0, ge=0, le=60_000)
    # Accepted for compatibility but never trusted on its own; see module docstring.
    connection_verified: bool = False


class SignalServerEngine:
    def __init__(self, log_path=None, db_path=None, database_url=None):
        """log_path = JSONL mirror; db_path/database_url = persistent ledger.

        Tests pass temp paths for both so real logs are never touched.
        """
        self.log_path = log_path or os.environ.get(
            "LEDGER_PATH", "logs/activeline_ledger.jsonl"
        )
        parent = os.path.dirname(self.log_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        self.ledger = PersistentLedger(db_path=db_path, database_url=database_url)
        # One-time migration: an existing JSONL ledger seeds an empty DB,
        # preserving the hash chain exactly.
        self.ledger.migrate_jsonl(self.log_path)
        self.prev_hash, self.event_counter = self.ledger.get_last_state()
        self.session_id = f"SESSION-{uuid.uuid4().hex[:6].upper()}"
        self.active_start_mono = None
        self.clients = set()
        self.recent_events = self.ledger.fetch_recent(limit=100)
        self._lock = threading.Lock()

    def _hash_record(self, payload: dict) -> str:
        raw = json.dumps(payload, sort_keys=True) + self.prev_hash
        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        self.prev_hash = digest
        return digest

    def emit_event(
        self,
        node_id: str,
        rotation: str,
        state: str,
        source: str = "SIMULATION_ENGINE",
        latency_ms: float = 0.0,
        connection_verified: bool = False,
    ) -> dict:
        if source == "SIMULATION_ENGINE":
            connection_verified = False  # simulated is never carrier-verified
        state = str(state).upper()
        with self._lock:
            self.event_counter += 1
            now_utc = (
                datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
            )
            now_mono = time.monotonic()
            if state == "DIALING":
                self.session_id = f"SESSION-{uuid.uuid4().hex[:6].upper()}"
                self.active_start_mono = None
            elif state == "ACTIVE" and self.active_start_mono is None:
                self.active_start_mono = now_mono
            elapsed = (
                round(now_mono - self.active_start_mono, 3)
                if self.active_start_mono is not None
                else 0.0
            )
            if state in ("IDLE", "DISCONNECTED", "FAILED"):
                self.active_start_mono = None
            record = {
                "event_id": f"CALL-{self.event_counter:06d}",
                "node_id": node_id,
                "rotation": rotation,
                "session_id": self.session_id,
                "event": f"CALL_{state}",
                "state": state,
                "timestamp_utc": now_utc,
                "monotonic_sec": round(now_mono, 4),
                "source": source,
                "duration_seconds": elapsed,
                "latency_ms": round(float(latency_ms), 2),
                "jitter_ms": round(float(latency_ms) * 0.14, 2),
                "packet_loss_pct": 0.0,
                "connection_verified": bool(connection_verified),
                "external_actions_enabled": False,
            }
            record["sha256_chain"] = self._hash_record(record)
            self.ledger.append(record)
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(record) + "\n")
            self.recent_events.insert(0, record)
            self.recent_events = self.recent_events[:100]
            return record

    async def broadcast(self, record: dict):
        dead = set()
        msg = json.dumps(record)
        for ws in list(self.clients):
            try:
                await ws.send_text(msg)
            except Exception:
                dead.add(ws)
        self.clients -= dead

    async def run_loop(self):
        while True:
            for state, hold_sec in STATE_FLOW:
                z_rec = self.emit_event(
                    "ZENITH-01", "CW_ORIGIN", state, "SIMULATION_ENGINE", 11.4, False
                )
                await self.broadcast(z_rec)
                await asyncio.sleep(0.18)
                recip_state = "RINGING" if state == "DIALING" else state
                s_rec = self.emit_event(
                    "SOLAR-02", "CCW_RECIPROCAL", recip_state,
                    "SIMULATION_ENGINE", 14.8, False,
                )
                await self.broadcast(s_rec)
                await asyncio.sleep(hold_sec)


engine = SignalServerEngine()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    task = asyncio.create_task(engine.run_loop())
    try:
        yield
    finally:
        task.cancel()


app = FastAPI(
    title="D3M13N CAPSULECRAFT // Signal-Server-Engine API Daemon",
    lifespan=lifespan,
)

_origins = [
    o.strip()
    for o in os.environ.get(
        "CORS_ORIGINS",
        "https://supranode00.github.io,http://localhost:8090,http://127.0.0.1:8090",
    ).split(",")
    if o.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-Observe-Token", "X-Capsulecraft-Token"],
)


@app.get("/api/health")
async def health():
    return {
        "status": "OPERATIONAL",
        "service": "D3M13N CAPSULECRAFT signal-server-engine",
        "mode": "SIMULATION_ENGINE + OBSERVE_INGEST",
        "connection_verified_default": False,
        "external_actions_enabled": False,
        "observe_token_configured": bool(_configured_observe_token()),
        "storage_backend": engine.ledger.backend,
        "tip_hash": engine.prev_hash[:16],
        "active_ws_clients": len(engine.clients),
        "total_events": engine.event_counter,
    }


@app.get("/api/verify-chain")
async def verify_chain():
    """Cryptographic audit: recompute the full SHA-256 chain from storage."""
    return engine.ledger.verify_integrity()


@app.get("/api/ledger")
async def get_ledger(limit: int = Query(default=25, ge=1, le=100)):
    return {"events": engine.ledger.fetch_recent(limit=limit)}


def _configured_observe_token() -> str:
    """Server-side token from env only; no default. Alias accepted."""
    return os.environ.get("OBSERVE_TOKEN") or os.environ.get(
        "CAPSULECRAFT_INGEST_TOKEN", ""
    )


@app.post("/api/observe")
async def ingest_observed(
    obs: ObservedEvent,
    x_observe_token: str | None = Header(default=None),
    x_capsulecraft_token: str | None = Header(default=None),
):
    # A missing/wrong token never rejects the event and never verifies it:
    # it is recorded UNVERIFIED. Verification is server-side only.
    configured = _configured_observe_token()
    presented = next(
        (h for h in (x_observe_token, x_capsulecraft_token) if isinstance(h, str) and h),
        "",
    )
    token_ok = bool(configured) and bool(presented) and hmac.compare_digest(
        presented, configured
    )
    rec = engine.emit_event(
        node_id=obs.node_id,
        rotation="DEVICE_OBSERVER",
        state=obs.state.value,
        source="ANDROID_TELECOM_OBSERVER" if token_ok else "ANDROID_TELECOM_OBSERVER_UNVERIFIED",
        latency_ms=obs.latency_ms,
        connection_verified=bool(obs.connection_verified and token_ok),
    )
    await engine.broadcast(rec)
    return rec


@app.websocket("/ws/telemetry")
async def telemetry_ws(websocket: WebSocket):
    await websocket.accept()
    engine.clients.add(websocket)
    try:
        for rec in reversed(engine.ledger.fetch_recent(limit=15)):
            await websocket.send_text(json.dumps(rec))
        while True:
            msg = await websocket.receive_text()
            if msg.strip().lower() == "ping":
                await websocket.send_text(json.dumps({"type": "pong"}))
    except WebSocketDisconnect:
        pass
    finally:
        engine.clients.discard(websocket)
