"""D3M13N CAPSULECRAFT signal-server-engine API daemon.

By Erik Ivan Rivera, DBA D3M13N 𖤐 CAPSULECRAFT.

SSE-001 Phase A+B (+ Phase C read-only carrier adapter scaffolding).

Safeguards (by design, not configuration):
- SIMULATION_ENGINE events always carry connection_verified=False,
  simulation=True, telemetry_source="SIMULATED".
- A client cannot self-assert verification. SSE-001: the observe token
  authenticates the observer only; connection_verified=True additionally
  requires the carrier adapter to independently report registered +
  session_established + media_verified and an ACTIVE/ANSWERED/HOLD
  state. Token alone never verifies.
- Operating mode (SIMULATION / CLOUD_CONNECTED / PRODUCTION) is derived
  server-side; a connected WebSocket without a carrier is at most
  CLOUD_CONNECTED with CONNECTION_VERIFIED: FALSE.
- Unavailable telemetry is null, never substituted with 0 and never
  derived (no latency*0.14) outside explicitly labelled simulation.
- Records are hash-chained server-side and HMAC-signed when
  EVENT_SIGNING_KEY is configured (explicitly UNSIGNED_NO_KEY otherwise).
- /ws/telemetry requires authentication when a daemon/observe token is
  configured (header token, or a single-use 60s ticket for browsers).
- external_actions_enabled is always False; this daemon only records
  and streams events. It never places calls, originates sessions, or
  contacts a carrier for call control. The Asterisk ARI adapter is
  read-only status checking only.
"""
import asyncio
import hashlib
import hmac
import json
import os
import secrets
import threading
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from enum import Enum

from fastapi import FastAPI, Header, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

try:
    from api.activation import (
        CarrierStatus,
        NodeRegistry,
        OperatingMode,
        VerificationSnapshot,
        apply_signature,
        carrier_adapter_from_env,
        derive_mode,
        sanitize_jitter_ms,
        sanitize_latency_ms,
        sanitize_packet_loss_pct,
        signing_key_from_env,
    )
    from api.mirror_pipeline import mirror_status
    from api.service_contact_points import (
        cheapest_path_estimate,
        load_registry,
        summary_counts,
    )
    from api.storage_ledger import ALL_RECORD_FIELDS, PersistentLedger
except ImportError:  # running inside api/ directly
    from activation import (  # type: ignore
        CarrierStatus,
        NodeRegistry,
        OperatingMode,
        VerificationSnapshot,
        apply_signature,
        carrier_adapter_from_env,
        derive_mode,
        sanitize_jitter_ms,
        sanitize_latency_ms,
        sanitize_packet_loss_pct,
        signing_key_from_env,
    )
    from mirror_pipeline import mirror_status  # type: ignore
    from service_contact_points import (  # type: ignore
        cheapest_path_estimate,
        load_registry,
        summary_counts,
    )
    from storage_ledger import ALL_RECORD_FIELDS, PersistentLedger  # type: ignore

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

SESSION_STATES = {"ACTIVE", "ANSWERED", "HOLD"}


class CallState(str, Enum):
    """Aligned with api.activation.NodeState (SSE-001 Module 03)."""

    OFFLINE = "OFFLINE"
    CONNECTING = "CONNECTING"
    REGISTERED = "REGISTERED"
    IDLE = "IDLE"
    DIALING = "DIALING"
    RINGING = "RINGING"
    ANSWERED = "ANSWERED"
    ACTIVE = "ACTIVE"
    HOLD = "HOLD"
    DISCONNECTED = "DISCONNECTED"
    FAILED = "FAILED"
    REJECTED = "REJECTED"
    UNAUTHORIZED = "UNAUTHORIZED"
    TIMEOUT = "TIMEOUT"


class ObservedEvent(BaseModel):
    node_id: str = Field(default="ANDROID-EDGE-01", pattern=r"^[A-Za-z0-9._-]{1,64}$")
    state: CallState
    # Measured values only; omitted/unavailable stays null, never 0.
    latency_ms: float | None = Field(default=None, ge=0, le=60_000)
    jitter_ms: float | None = Field(default=None, ge=0, le=60_000)
    packet_loss_pct: float | None = Field(default=None, ge=0, le=100)
    session_id: str | None = Field(default=None, max_length=128)
    media_verified: bool = False  # accepted, never trusted alone
    # Accepted for compatibility but never trusted on its own; see docstring.
    connection_verified: bool = False


class NodeHeartbeat(BaseModel):
    state: CallState
    session_id: str | None = Field(default=None, max_length=128)
    latency_ms: float | None = Field(default=None, ge=0, le=60_000)
    jitter_ms: float | None = Field(default=None, ge=0, le=60_000)
    packet_loss_pct: float | None = Field(default=None, ge=0, le=100)


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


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
        # SSE-001: node registry + carrier adapter. carrier_adapter=None
        # means "build from env on each status check" (so disconnecting
        # infrastructure changes the reported state); tests may inject a
        # fake adapter object with a .status() -> CarrierStatus method.
        self.node_registry = NodeRegistry()
        self.carrier_adapter = None
        # Single-use WS tickets: sha256(ticket) -> expiry epoch seconds.
        self._ws_tickets = {}
        self._ticket_lock = threading.Lock()

    # -- carrier -----------------------------------------------------------
    def carrier_status(self) -> CarrierStatus:
        adapter = self.carrier_adapter or carrier_adapter_from_env()
        try:
            return adapter.status()
        except Exception:  # adapter must fail closed, never fabricate
            return CarrierStatus(
                configured=False, source="ADAPTER_ERROR",
                detail="CARRIER_UNAVAILABLE: carrier adapter error; "
                       "fail-closed.",
            )

    # -- WS tickets ----------------------------------------------------------
    def issue_ws_ticket(self, ttl_sec=60) -> str:
        ticket = secrets.token_urlsafe(32)
        digest = hashlib.sha256(ticket.encode("utf-8")).hexdigest()
        with self._ticket_lock:
            now = time.time()
            self._ws_tickets = {
                k: v for k, v in self._ws_tickets.items() if v > now
            }
            self._ws_tickets[digest] = now + ttl_sec
        return ticket

    def consume_ws_ticket(self, ticket) -> bool:
        """Single-use: a valid ticket is burned whether expired or not."""
        if not ticket or not isinstance(ticket, str):
            return False
        digest = hashlib.sha256(ticket.encode("utf-8")).hexdigest()
        with self._ticket_lock:
            expiry = self._ws_tickets.pop(digest, None)
        return expiry is not None and expiry > time.time()

    # -- event emission ------------------------------------------------------
    def _hash_record(self, record: dict, previous_hash: str) -> str:
        # Hashed payload = ALL_RECORD_FIELDS (legacy fields + SSE-001
        # fields incl. previous_hash), excluding sha256_chain/event_hash/
        # signature/signature_status. See api/storage_ledger.py.
        payload = {field: record[field] for field in ALL_RECORD_FIELDS}
        raw = json.dumps(payload, sort_keys=True) + previous_hash
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def emit_event(
        self,
        node_id: str,
        rotation: str,
        state: str,
        source: str = "SIMULATION_ENGINE",
        latency_ms: float | None = None,
        connection_verified: bool = False,
        *,
        jitter_ms: float | None = None,
        packet_loss_pct: float | None = None,
        simulation: bool | None = None,
        carrier_registered: bool = False,
        session_established: bool = False,
        media_verified: bool = False,
        telemetry_source: str | None = None,
        session_id: str | None = None,
    ) -> dict:
        if simulation is None:
            simulation = source == "SIMULATION_ENGINE"
        state = str(state).upper()
        if simulation:
            # Simulated is never carrier-verified, whatever was claimed.
            connection_verified = False
            carrier_registered = session_established = media_verified = False
            latency = sanitize_latency_ms(latency_ms)
            # Simulated metrics are derived placeholders, labelled as such.
            jitter = sanitize_jitter_ms(jitter_ms)
            if jitter is None and latency is not None:
                jitter = round(latency * 0.14, 2)
            loss = sanitize_packet_loss_pct(packet_loss_pct)
            if loss is None:
                loss = 0.0
            telemetry = telemetry_source or "SIMULATED"
        else:
            latency = sanitize_latency_ms(latency_ms)
            jitter = sanitize_jitter_ms(jitter_ms)
            loss = sanitize_packet_loss_pct(packet_loss_pct)
            telemetry = telemetry_source or (
                "MEASURED"
                if any(v is not None for v in (latency, jitter, loss))
                else "UNAVAILABLE"
            )
            # Verification is gated here as a last line of defence: even
            # an internal caller cannot record a verified connection
            # without carrier + session + media + a session state.
            connection_verified = bool(
                connection_verified
                and carrier_registered
                and session_established
                and media_verified
                and state in SESSION_STATES
            )
        with self._lock:
            self.event_counter += 1
            now_mono = time.monotonic()
            if state == "DIALING" and session_id is None:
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
            previous_hash = self.prev_hash
            record = {
                "event_id": f"CALL-{self.event_counter:06d}",
                "node_id": node_id,
                "rotation": rotation,
                "session_id": session_id or self.session_id,
                "event": f"CALL_{state}",
                "state": state,
                "timestamp_utc": _utc_now(),
                "monotonic_sec": round(now_mono, 4),
                "source": source,
                "duration_seconds": elapsed,
                "latency_ms": latency,
                "jitter_ms": jitter,
                "packet_loss_pct": loss,
                "connection_verified": bool(connection_verified),
                "external_actions_enabled": False,
                # SSE-001 fields (part of the hashed payload):
                "simulation": bool(simulation),
                "carrier_registered": bool(carrier_registered),
                "session_established": bool(session_established),
                "media_verified": bool(media_verified),
                "previous_hash": previous_hash,
                "telemetry_source": telemetry,
            }
            digest = self._hash_record(record, previous_hash)
            record["sha256_chain"] = digest
            record["event_hash"] = digest  # alias of sha256_chain
            apply_signature(record, signing_key_from_env())
            self.prev_hash = digest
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
    allow_headers=[
        "Content-Type", "Authorization", "X-Observe-Token",
        "X-Capsulecraft-Token", "X-Daemon-Token", "X-Node-Token",
    ],
)


# --------------------------------------------------------------------------
# Auth helpers (env only, no defaults, constant-time compare)
# --------------------------------------------------------------------------

def _configured_observe_token() -> str:
    """Server-side observe token from env only; alias accepted."""
    return os.environ.get("OBSERVE_TOKEN") or os.environ.get(
        "CAPSULECRAFT_INGEST_TOKEN", ""
    )


def _configured_daemon_token() -> str:
    """DAEMON_ACCESS_TOKEN, falling back to the observe token."""
    return os.environ.get("DAEMON_ACCESS_TOKEN") or _configured_observe_token()


def _token_ok(presented, configured) -> bool:
    return bool(configured) and bool(presented) and hmac.compare_digest(
        str(presented), configured
    )


def _presented_token(authorization=None, *headers) -> str:
    if isinstance(authorization, str) and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
        if token:
            return token
    for header in headers:
        if isinstance(header, str) and header:
            return header
    return ""


def _daemon_authenticated(authorization=None, x_daemon_token=None,
                          x_observe_token=None, x_capsulecraft_token=None) -> bool:
    presented = _presented_token(
        authorization, x_daemon_token, x_observe_token, x_capsulecraft_token
    )
    return _token_ok(presented, _configured_daemon_token())


# --------------------------------------------------------------------------
# Activation status (SSE-001 Modules 06/08/11)
# --------------------------------------------------------------------------

def build_activation_status(daemon_authenticated: bool) -> dict:
    carrier = engine.carrier_status()
    nodes = engine.node_registry.snapshot()
    snapshot = VerificationSnapshot(
        daemon_authenticated=bool(daemon_authenticated),
        carrier_registered=carrier.registered,
        session_established=carrier.session_established,
        media_verified=carrier.media_verified,
        simulation=False,  # facts below are real server-side checks
    )
    mode = derive_mode(snapshot)
    recent = engine.recent_events
    real_events = [
        r for r in recent
        if r.get("simulation") is False and r.get("source") != "SIMULATION_ENGINE"
    ]
    checklist = {
        # This daemon is responding, so the daemon itself is running.
        "cloud_daemon_running": True,
        "ws_auth_configured": bool(_configured_daemon_token()),
        "carrier_provisioned": carrier.configured,
        "sip_registered": carrier.registered,
        "zenith_authenticated": bool(nodes["ZENITH-01"]["authenticated"]),
        "solar_authenticated": bool(nodes["SOLAR-02"]["authenticated"]),
        "real_signaling_events": bool(real_events),
        "test_session_established": carrier.session_established,
        "media_verified": carrier.media_verified,
        "telemetry_measured": any(
            r.get("telemetry_source") == "MEASURED" for r in real_events
        ),
        "ledger_server_side": True,  # browser cannot append to this ledger
        "signatures_verifiable": bool(signing_key_from_env()),
        # Enforced in emit_event + frontend guard; covered by tests.
        "simulation_cannot_impersonate_production": True,
        # Carrier status is re-checked on every request (never cached)
        # and node DISCONNECTED/OFFLINE transitions are accepted, so
        # disconnecting infrastructure changes the reported state.
        "disconnect_changes_state": True,
    }
    return {
        "type": "activation_status",
        "module": "SSE-001",
        "mode": mode.value,
        "simulation": mode is OperatingMode.SIMULATION,
        "connection_verified": snapshot.connection_verified,
        "daemon_authenticated": bool(daemon_authenticated),
        "ws_auth_configured": checklist["ws_auth_configured"],
        "carrier": carrier.to_dict(),
        "nodes": nodes,
        "checklist": checklist,
        "external_actions_enabled": False,
        "timestamp_utc": _utc_now(),
    }


@app.get("/api/health")
async def health():
    # Unauthenticated view: mode can never be PRODUCTION here; use
    # GET /api/activation/status with a daemon token for the full check.
    activation = build_activation_status(daemon_authenticated=False)
    carrier = activation["carrier"]
    return {
        "status": "OPERATIONAL",
        "service": "D3M13N CAPSULECRAFT signal-server-engine",
        "mode": "SIMULATION_ENGINE + OBSERVE_INGEST",
        "activation_mode": activation["mode"],
        "carrier_status": {
            "configured": carrier["configured"],
            "registered": carrier["registered"],
            "session_established": carrier["session_established"],
            "media_verified": carrier["media_verified"],
            "source": carrier["source"],
        },
        "connection_verified_default": False,
        "external_actions_enabled": False,
        "observe_token_configured": bool(_configured_observe_token()),
        "ws_auth_configured": activation["ws_auth_configured"],
        "storage_backend": engine.ledger.backend,
        "tip_hash": engine.prev_hash[:16],
        "active_ws_clients": len(engine.clients),
        "total_events": engine.event_counter,
    }


@app.get("/api/activation/status")
async def activation_status(
    authorization: str | None = Header(default=None),
    x_daemon_token: str | None = Header(default=None),
    x_observe_token: str | None = Header(default=None),
    x_capsulecraft_token: str | None = Header(default=None),
):
    authenticated = _daemon_authenticated(
        authorization, x_daemon_token, x_observe_token, x_capsulecraft_token
    )
    return build_activation_status(daemon_authenticated=authenticated)


@app.post("/api/ws-ticket")
async def ws_ticket(
    authorization: str | None = Header(default=None),
    x_daemon_token: str | None = Header(default=None),
    x_observe_token: str | None = Header(default=None),
    x_capsulecraft_token: str | None = Header(default=None),
):
    """Single-use 60s WebSocket ticket (browsers cannot set WS headers).

    The daemon token itself never travels in a URL. When no token is
    configured the ticket is issued unauthenticated for local simulation
    only and ws_auth_configured reports false; mode can never be
    PRODUCTION in that configuration.
    """
    configured = _configured_daemon_token()
    authenticated = _daemon_authenticated(
        authorization, x_daemon_token, x_observe_token, x_capsulecraft_token
    )
    if configured and not authenticated:
        return JSONResponse(
            {"error": "UNAUTHORIZED", "detail": "Valid daemon token required."},
            status_code=401,
        )
    return {
        "ticket": engine.issue_ws_ticket(ttl_sec=60),
        "expires_in_sec": 60,
        "ws_auth_configured": bool(configured),
        "daemon_authenticated": authenticated,
        "external_actions_enabled": False,
    }


@app.post("/api/nodes/{node_id}/heartbeat")
async def node_heartbeat(
    node_id: str,
    beat: NodeHeartbeat,
    x_node_token: str | None = Header(default=None),
):
    """Authenticated node heartbeat; server validates state + carrier.

    Rejected ACTIVE-without-carrier-session returns 409 and records
    nothing as ACTIVE (nothing is recorded at all for a rejection).
    """
    carrier = engine.carrier_status()
    result = engine.node_registry.heartbeat(
        node_id, x_node_token, beat.state.value, carrier,
        session_id=beat.session_id,
    )
    if not result.accepted:
        status_code = {
            "UNAUTHORIZED": 401, "UNKNOWN_NODE": 404,
        }.get(result.reason, 409)
        return JSONResponse(
            {
                "accepted": False,
                "reason": result.reason,
                "node": result.node,
                "external_actions_enabled": False,
            },
            status_code=status_code,
        )
    node = result.node
    rec = engine.emit_event(
        node_id=node_id,
        rotation=node["rotation"],
        state=beat.state.value,
        source="NODE_HEARTBEAT",
        latency_ms=beat.latency_ms,
        connection_verified=True,  # gated in emit_event on carrier facts
        jitter_ms=beat.jitter_ms,
        packet_loss_pct=beat.packet_loss_pct,
        simulation=False,
        carrier_registered=carrier.registered,
        session_established=carrier.session_established,
        media_verified=carrier.media_verified,
        session_id=beat.session_id or carrier.session_id,
    )
    await engine.broadcast(rec)
    return {
        "accepted": True,
        "reason": result.reason,
        "node": node,
        "record": rec,
        "activation": build_activation_status(daemon_authenticated=True),
        "external_actions_enabled": False,
    }


@app.get("/api/service-contact-points")
async def service_contact_points():
    """Enabling service contact points (SSE-001 supplement), read-only.

    Returns the registry plus summary counts and the cheapest-path
    estimate. No outreach, no external calls, no account creation:
    Erik signs up himself in each provider portal.
    """
    try:
        registry = load_registry()
    except (OSError, ValueError) as exc:
        return JSONResponse(
            {"error": "REGISTRY_UNAVAILABLE", "detail": str(exc),
             "external_actions_enabled": False},
            status_code=500,
        )
    return {
        "registry": registry,
        "summary": summary_counts(registry),
        "cheapest_path_estimate": cheapest_path_estimate(registry),
        "external_actions_enabled": False,
    }


@app.get("/api/mirror-pipeline")
async def mirror_pipeline_status(
    t: float = Query(default=0.0, ge=0, le=86_400),
    period: float = Query(default=3600.0, ge=1, le=86_400),
):
    """Mirror pipeline / reflective tunnel model, read-only.

    Explicitly SIMULATED/symbolic: front-facing vs backplane planes,
    raw signal conversion stages, code-of-law compartment, and
    oscillating zenith/diagonal access. ``t`` (seconds, 0..86400) and
    ``period`` (seconds, 1..86400) sample the oscillation. Always
    simulation=true, connection_verified=false,
    external_actions_enabled=false; agency/provider endpoints are
    NOT ATTACHED until Erik provisions them himself.
    """
    return mirror_status(t_seconds=t, period_seconds=period)


@app.get("/api/verify-chain")
async def verify_chain():
    """Cryptographic audit: recompute the full SHA-256 chain from storage."""
    return engine.ledger.verify_integrity()


@app.get("/api/ledger")
async def get_ledger(limit: int = Query(default=25, ge=1, le=100)):
    return {"events": engine.ledger.fetch_recent(limit=limit)}


@app.post("/api/observe")
async def ingest_observed(
    obs: ObservedEvent,
    x_observe_token: str | None = Header(default=None),
    x_capsulecraft_token: str | None = Header(default=None),
):
    # SSE-001: the token authenticates the observer only. A missing/wrong
    # token never rejects the event and never verifies it; and even a
    # correct token does NOT verify a connection by itself — the carrier
    # adapter must independently confirm registration + session + media.
    configured = _configured_observe_token()
    presented = _presented_token(None, x_observe_token, x_capsulecraft_token)
    token_ok = _token_ok(presented, configured)
    carrier = engine.carrier_status()
    session_match = (
        not obs.session_id or not carrier.session_id
        or obs.session_id == carrier.session_id
    )
    verified = bool(
        token_ok
        and carrier.registered
        and carrier.session_established
        and carrier.media_verified
        and obs.state.value in SESSION_STATES
        and session_match
    )
    rec = engine.emit_event(
        node_id=obs.node_id,
        rotation="DEVICE_OBSERVER",
        state=obs.state.value,
        source="ANDROID_TELECOM_OBSERVER" if token_ok else "ANDROID_TELECOM_OBSERVER_UNVERIFIED",
        latency_ms=obs.latency_ms,
        connection_verified=verified,
        jitter_ms=obs.jitter_ms,
        packet_loss_pct=obs.packet_loss_pct,
        simulation=False,
        carrier_registered=carrier.registered,
        session_established=carrier.session_established,
        media_verified=carrier.media_verified,
        session_id=obs.session_id or carrier.session_id,
    )
    await engine.broadcast(rec)
    return rec


@app.websocket("/ws/telemetry")
async def telemetry_ws(websocket: WebSocket):
    # When a daemon/observe token is configured, require a header token
    # (non-browser clients) or a single-use ?ticket= (browsers). Without
    # a configured token the socket still serves local simulation, but
    # the status frame reports ws_auth_configured=false and the mode can
    # never be PRODUCTION.
    configured = _configured_daemon_token()
    headers = websocket.headers
    header_ok = _daemon_authenticated(
        headers.get("authorization"),
        headers.get("x-daemon-token"),
        headers.get("x-observe-token"),
        headers.get("x-capsulecraft-token"),
    )
    ticket_ok = engine.consume_ws_ticket(websocket.query_params.get("ticket"))
    authenticated = bool(configured) and (header_ok or ticket_ok)
    if configured and not authenticated:
        await websocket.close(code=4401)
        return
    await websocket.accept()
    engine.clients.add(websocket)
    try:
        # Server status frame first: the frontend derives its mode from
        # this, never from its own claims (SSE-001 Module 06/08).
        await websocket.send_text(
            json.dumps(build_activation_status(daemon_authenticated=authenticated))
        )
        for rec in reversed(engine.ledger.fetch_recent(limit=15)):
            await websocket.send_text(json.dumps(rec))
        while True:
            msg = await websocket.receive_text()
            text = msg.strip()
            if text.lower() == "ping":
                await websocket.send_text(json.dumps({
                    "type": "pong",
                    "server_timestamp_utc": _utc_now(),
                    "monotonic_sec": round(time.monotonic(), 4),
                }))
                continue
            try:
                frame = json.loads(text)
            except (ValueError, TypeError):
                continue
            if isinstance(frame, dict) and frame.get("type") == "ping":
                # Echo the client's timestamp so the frontend measures
                # real round-trip latency itself.
                await websocket.send_text(json.dumps({
                    "type": "pong",
                    "client_ts": frame.get("client_ts"),
                    "server_timestamp_utc": _utc_now(),
                    "monotonic_sec": round(time.monotonic(), 4),
                }))
    except WebSocketDisconnect:
        pass
    finally:
        engine.clients.discard(websocket)
