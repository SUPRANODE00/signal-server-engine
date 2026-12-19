"""SSE-001 real-world activation core for signal-server-engine.

By Erik Ivan Rivera, DBA D3M13N 𖤐 CAPSULECRAFT.

Module SSE-001 (v1.0) Phase A+B plus Phase C read-only adapter
scaffolding. Standard library only.

Design rules enforced here (not configuration):

- The browser/frontend never declares a connection active. Operating
  mode is derived server-side from a :class:`VerificationSnapshot`.
- ``PRODUCTION`` (and ``connection_verified``) require ALL of: daemon
  authenticated, carrier registered, session established, media
  verified, and ``simulation`` false. A WebSocket connection alone is
  ``CLOUD_CONNECTED`` at best, never production.
- Unavailable telemetry stays ``None``. It is never substituted with 0.
- Event signing uses HMAC-SHA256 with a key from the environment only
  (``EVENT_SIGNING_KEY``); there is no default key. Without a key,
  records are explicitly ``UNSIGNED_NO_KEY``.
- The carrier adapter is READ-ONLY. It never originates calls, never
  calls any originate/call endpoint, and fails closed (all false) on
  any error, timeout, or missing configuration.
  ``external_actions_enabled`` remains false everywhere.
- Node tokens come from the environment only
  (``ZENITH01_NODE_TOKEN`` / ``SOLAR02_NODE_TOKEN``), are compared in
  constant time, and have no defaults. A node claiming ACTIVE /
  ANSWERED / HOLD without a carrier-confirmed session is rejected.
"""
import base64
import hashlib
import hmac
import json
import math
import os
import threading
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum

# --------------------------------------------------------------------------
# Node state machine (SSE-001 Module 03)
# --------------------------------------------------------------------------


class NodeState(str, Enum):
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


# Allowed transitions. Same-state heartbeats are always allowed and are
# handled in validate_transition, so they are not listed here.
# CONNECTING -> IDLE is permitted for a daemon-authenticated node whose
# carrier registration is not (yet) verified: IDLE then means "present
# and idle at the daemon", never "carrier registered" (that is the
# REGISTERED state, which the registry gates on the carrier adapter).
ALLOWED_TRANSITIONS = {
    NodeState.OFFLINE: {NodeState.CONNECTING},
    NodeState.CONNECTING: {
        NodeState.REGISTERED, NodeState.IDLE, NodeState.DISCONNECTED,
        NodeState.OFFLINE, NodeState.FAILED, NodeState.REJECTED,
        NodeState.UNAUTHORIZED, NodeState.TIMEOUT,
    },
    NodeState.REGISTERED: {
        NodeState.IDLE, NodeState.DIALING, NodeState.DISCONNECTED,
        NodeState.OFFLINE, NodeState.FAILED, NodeState.TIMEOUT,
    },
    NodeState.IDLE: {
        NodeState.DIALING, NodeState.RINGING, NodeState.CONNECTING,
        NodeState.DISCONNECTED, NodeState.OFFLINE, NodeState.FAILED,
    },
    NodeState.DIALING: {
        NodeState.RINGING, NodeState.ANSWERED, NodeState.ACTIVE,
        NodeState.DISCONNECTED, NodeState.FAILED, NodeState.REJECTED,
        NodeState.TIMEOUT,
    },
    NodeState.RINGING: {
        NodeState.ANSWERED, NodeState.ACTIVE, NodeState.DISCONNECTED,
        NodeState.FAILED, NodeState.REJECTED, NodeState.TIMEOUT,
    },
    NodeState.ANSWERED: {
        NodeState.ACTIVE, NodeState.HOLD, NodeState.DISCONNECTED,
        NodeState.FAILED,
    },
    NodeState.ACTIVE: {
        NodeState.HOLD, NodeState.DISCONNECTED, NodeState.FAILED,
    },
    NodeState.HOLD: {
        NodeState.ACTIVE, NodeState.DISCONNECTED, NodeState.FAILED,
    },
    NodeState.DISCONNECTED: {
        NodeState.OFFLINE, NodeState.CONNECTING, NodeState.IDLE,
    },
    NodeState.FAILED: {
        NodeState.OFFLINE, NodeState.CONNECTING, NodeState.IDLE,
        NodeState.DISCONNECTED,
    },
    NodeState.REJECTED: {
        NodeState.OFFLINE, NodeState.CONNECTING, NodeState.IDLE,
        NodeState.DISCONNECTED,
    },
    NodeState.UNAUTHORIZED: {NodeState.OFFLINE, NodeState.CONNECTING},
    NodeState.TIMEOUT: {
        NodeState.OFFLINE, NodeState.CONNECTING, NodeState.IDLE,
        NodeState.DISCONNECTED, NodeState.FAILED,
    },
}

# States that assert an established communications session. The node
# registry rejects these unless the carrier adapter independently
# reports an established session (SSE-001 Modules 03/08).
SESSION_STATES = {NodeState.ANSWERED, NodeState.ACTIVE, NodeState.HOLD}


def _coerce_state(value):
    if isinstance(value, NodeState):
        return value
    try:
        return NodeState(str(value).strip().upper())
    except (ValueError, AttributeError):
        return None


def validate_transition(old, new) -> bool:
    """True if old -> new is allowed (same-state heartbeat allowed)."""
    old_state, new_state = _coerce_state(old), _coerce_state(new)
    if old_state is None or new_state is None:
        return False
    if old_state is new_state:
        return True
    return new_state in ALLOWED_TRANSITIONS.get(old_state, set())


# --------------------------------------------------------------------------
# Operating modes (SSE-001 Module 06)
# --------------------------------------------------------------------------


class OperatingMode(str, Enum):
    SIMULATION = "SIMULATION"
    CLOUD_CONNECTED = "CLOUD_CONNECTED"
    PRODUCTION = "PRODUCTION"


@dataclass(frozen=True)
class VerificationSnapshot:
    """Authoritative verification facts, all server-side sourced."""

    daemon_authenticated: bool = False
    carrier_registered: bool = False
    session_established: bool = False
    media_verified: bool = False
    simulation: bool = True

    @property
    def connection_verified(self) -> bool:
        """True ONLY when every production check passes (SSE-001 §6/§11)."""
        return bool(
            self.daemon_authenticated
            and self.carrier_registered
            and self.session_established
            and self.media_verified
            and not self.simulation
        )


def derive_mode(snapshot: VerificationSnapshot) -> OperatingMode:
    """PRODUCTION only if fully verified; daemon auth alone is
    CLOUD_CONNECTED (carrier NOT VERIFIED); anything else SIMULATION."""
    if snapshot.connection_verified:
        return OperatingMode.PRODUCTION
    if snapshot.daemon_authenticated:
        return OperatingMode.CLOUD_CONNECTED
    return OperatingMode.SIMULATION


# --------------------------------------------------------------------------
# Telemetry validation (SSE-001 Module 04)
# --------------------------------------------------------------------------

MAX_LATENCY_MS = 60_000.0
MAX_JITTER_MS = 60_000.0
MAX_PACKET_LOSS_PCT = 100.0


def sanitize_measurement(value, maximum, allow_zero=True):
    """Return a measured float, or None when unavailable/invalid.

    Policy (documented choice): invalid input is rejected by returning
    ``None`` rather than raising, and ``None`` is preserved as
    unavailable. A value is NEVER substituted with 0. Booleans, NaN,
    infinities, negatives, and values above ``maximum`` are invalid.
    ``allow_zero=False`` treats an exact 0 as the legacy "unavailable"
    sentinel (used for latency/jitter from older observer bridges,
    where 0 ms was a placeholder, not a measurement). Packet loss
    keeps ``allow_zero=True`` because a measured 0% loss is real.
    """
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(number) or math.isinf(number):
        return None
    if number < 0 or number > maximum:
        return None
    if number == 0 and not allow_zero:
        return None
    return round(number, 2)


def sanitize_latency_ms(value):
    return sanitize_measurement(value, MAX_LATENCY_MS, allow_zero=False)


def sanitize_jitter_ms(value):
    return sanitize_measurement(value, MAX_JITTER_MS, allow_zero=False)


def sanitize_packet_loss_pct(value):
    return sanitize_measurement(value, MAX_PACKET_LOSS_PCT, allow_zero=True)


# --------------------------------------------------------------------------
# Server-side event signing (SSE-001 Module 05)
# --------------------------------------------------------------------------

SIGNATURE_STATUS_SIGNED = "SIGNED_HMAC_SHA256"
SIGNATURE_STATUS_UNSIGNED = "UNSIGNED_NO_KEY"
_SIGNATURE_FIELDS = ("signature", "signature_status")


def signing_key_from_env() -> str:
    """EVENT_SIGNING_KEY from the environment only; no default."""
    return os.environ.get("EVENT_SIGNING_KEY", "")


def _canonical_json(record: dict) -> bytes:
    payload = {k: v for k, v in record.items() if k not in _SIGNATURE_FIELDS}
    return json.dumps(
        payload, sort_keys=True, separators=(",", ":"), default=str
    ).encode("utf-8")


def sign_event(record: dict, key: str):
    """HMAC-SHA256 hex signature over canonical JSON, or None w/o key."""
    if not key:
        return None
    return hmac.new(
        key.encode("utf-8"), _canonical_json(record), hashlib.sha256
    ).hexdigest()


def verify_event_signature(record: dict, key: str) -> bool:
    """True only if a key is configured and the signature matches."""
    if not key or not isinstance(record, dict):
        return False
    presented = record.get("signature")
    if not presented or not isinstance(presented, str):
        return False
    expected = sign_event(record, key)
    return bool(expected) and hmac.compare_digest(presented, expected)


def apply_signature(record: dict, key: str) -> dict:
    """Set signature/signature_status in place; unsigned is explicit."""
    signature = sign_event(record, key)
    record["signature"] = signature
    record["signature_status"] = (
        SIGNATURE_STATUS_SIGNED if signature else SIGNATURE_STATUS_UNSIGNED
    )
    return record


# --------------------------------------------------------------------------
# Carrier adapter (SSE-001 Module 02, Phase C read-only scaffolding)
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class CarrierStatus:
    configured: bool = False
    registered: bool = False
    session_established: bool = False
    media_verified: bool = False
    source: str = "NOT_CONFIGURED"
    detail: str = "No carrier/PBX adapter configured."
    session_id: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


class UnavailableCarrierAdapter:
    """Default adapter: no carrier provisioned; never fabricates."""

    def status(self) -> CarrierStatus:
        return CarrierStatus(
            configured=False,
            registered=False,
            session_established=False,
            media_verified=False,
            source="NOT_CONFIGURED",
            detail=(
                "CARRIER_UNAVAILABLE: no authorized SIP trunk/PBX is "
                "configured (ARI_BASE_URL unset). Phase C provisioning "
                "is pending; nothing is registered or verified."
            ),
            session_id=None,
        )


class AsteriskAriAdapter:
    """Read-only Asterisk ARI status client (Phase C scaffolding).

    UNVERIFIED against a live Asterisk: implemented from the ARI REST
    shape (GET /endpoints/{tech}/{resource}, GET /channels,
    GET /bridges) and unit-tested with a mocked urlopen only.

    It issues GET requests only. It NEVER calls originate or any other
    call-control endpoint; ``external_actions_enabled`` stays false and
    call origination does not exist in this codebase.

    Configuration (environment only, no defaults for secrets):
    ``ARI_BASE_URL`` (e.g. https://pbx.example.com:8089/ari),
    ``ARI_USERNAME``, ``ARI_PASSWORD``, ``ARI_TRUNK_ENDPOINT``
    (PJSIP endpoint name, or ``TECH/name``).

    Registration is reported only when ARI says the endpoint state is
    ``online``. A session is reported only when ARI lists a channel in
    state ``Up``. Media is reported verified only when that Up channel
    is in an ARI bridge with at least one other channel (a media path
    through the PBX); a lone Up channel does not verify media. Any
    error/timeout/missing configuration fails closed to false values.
    """

    def __init__(self, base_url=None, username=None, password=None,
                 trunk_endpoint=None, timeout_sec=3.0):
        self.base_url = (base_url or "").rstrip("/")
        self.username = username or ""
        self.password = password or ""
        self.trunk_endpoint = trunk_endpoint or ""
        self.timeout_sec = timeout_sec

    @classmethod
    def from_env(cls):
        return cls(
            base_url=os.environ.get("ARI_BASE_URL", ""),
            username=os.environ.get("ARI_USERNAME", ""),
            password=os.environ.get("ARI_PASSWORD", ""),
            trunk_endpoint=os.environ.get("ARI_TRUNK_ENDPOINT", ""),
        )

    def _get_json(self, path):
        """GET-only ARI read. Raises on any failure; caller fails closed."""
        request = urllib.request.Request(
            self.base_url + path, method="GET",
            headers={"Accept": "application/json"},
        )
        if self.username or self.password:
            credential = base64.b64encode(
                f"{self.username}:{self.password}".encode("utf-8")
            ).decode("ascii")
            request.add_header("Authorization", f"Basic {credential}")
        with urllib.request.urlopen(request, timeout=self.timeout_sec) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def _endpoint_path(self):
        endpoint = self.trunk_endpoint.strip()
        if "/" in endpoint:
            tech, _, resource = endpoint.partition("/")
        else:
            tech, resource = "PJSIP", endpoint
        return "/endpoints/{}/{}".format(
            urllib.parse.quote(tech, safe=""),
            urllib.parse.quote(resource, safe=""),
        )

    def status(self) -> CarrierStatus:
        if not self.base_url:
            return UnavailableCarrierAdapter().status()
        if not self.trunk_endpoint:
            return CarrierStatus(
                configured=True, source="ASTERISK_ARI",
                detail="ARI_BASE_URL set but ARI_TRUNK_ENDPOINT is unset; "
                       "registration cannot be checked (fail-closed).",
            )
        try:
            endpoint = self._get_json(self._endpoint_path())
        except Exception as exc:  # any error fails closed, never fabricates
            return CarrierStatus(
                configured=True, source="ASTERISK_ARI",
                detail=f"CARRIER_UNAVAILABLE: ARI endpoint check failed "
                       f"({type(exc).__name__}); fail-closed.",
            )
        registered = (
            isinstance(endpoint, dict)
            and str(endpoint.get("state", "")).lower() == "online"
        )
        if not registered:
            return CarrierStatus(
                configured=True, registered=False, source="ASTERISK_ARI",
                detail="ARI reports trunk endpoint not online; "
                       "SIP registration not verified.",
            )
        session_id = None
        media_verified = False
        detail = "ARI reports trunk endpoint online (registered)."
        try:
            channels = self._get_json("/channels")
            up = [
                c for c in channels
                if isinstance(c, dict)
                and str(c.get("state", "")).lower() == "up"
            ] if isinstance(channels, list) else []
            if up:
                session_id = str(up[0].get("id") or "") or None
                detail += " ARI lists an Up channel (session established)."
                try:
                    bridges = self._get_json("/bridges")
                    if isinstance(bridges, list) and session_id:
                        media_verified = any(
                            isinstance(b, dict)
                            and session_id in (b.get("channels") or [])
                            and len(b.get("channels") or []) >= 2
                            for b in bridges
                        )
                    detail += (
                        " Media verified via ARI bridge membership."
                        if media_verified else
                        " Media not verified (no bridged Up channel)."
                    )
                except Exception:
                    detail += " Media check failed; media not verified."
            else:
                detail += " No Up channel; no session established."
        except Exception as exc:
            detail += (
                f" Channel check failed ({type(exc).__name__}); "
                "session/media not verified (fail-closed)."
            )
        return CarrierStatus(
            configured=True,
            registered=True,
            session_established=session_id is not None,
            media_verified=media_verified,
            source="ASTERISK_ARI",
            detail=detail,
            session_id=session_id,
        )


def carrier_adapter_from_env():
    """ARI adapter only when ARI_BASE_URL is set; else unavailable."""
    if os.environ.get("ARI_BASE_URL"):
        return AsteriskAriAdapter.from_env()
    return UnavailableCarrierAdapter()


# --------------------------------------------------------------------------
# Node registry (SSE-001 Module 03)
# --------------------------------------------------------------------------

NODE_DEFINITIONS = {
    "ZENITH-01": {
        "rotation": "CW_ORIGIN", "polarity": "POSITIVE",
        "generation": "CLOCKWISE", "role": "ORIGIN",
        "token_env": "ZENITH01_NODE_TOKEN",
    },
    "SOLAR-02": {
        "rotation": "CCW_RECIPROCAL", "polarity": "NEGATIVE",
        "generation": "COUNTERCLOCKWISE", "role": "RECIPROCAL",
        "token_env": "SOLAR02_NODE_TOKEN",
    },
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


@dataclass
class NodeRecord:
    node_id: str
    rotation: str
    polarity: str
    generation: str
    role: str
    state: NodeState = NodeState.OFFLINE
    authenticated: bool = False
    session_id: str | None = None
    last_seen_utc: str | None = None
    last_reason: str = "INITIAL_OFFLINE"

    def to_dict(self) -> dict:
        data = asdict(self)
        data["state"] = self.state.value
        return data


@dataclass
class HeartbeatResult:
    accepted: bool
    reason: str
    node: dict = field(default_factory=dict)


class NodeRegistry:
    """ZENITH-01 / SOLAR-02 registry with server-side validation.

    ``tokens`` may inject a {node_id: token} map (tests); otherwise each
    node's token is read from its environment variable at heartbeat
    time. There are no default tokens: an unconfigured node token means
    every heartbeat for that node is UNAUTHORIZED.
    """

    def __init__(self, tokens=None):
        self._tokens = tokens
        self._lock = threading.Lock()
        self._nodes = {
            node_id: NodeRecord(
                node_id=node_id,
                rotation=spec["rotation"], polarity=spec["polarity"],
                generation=spec["generation"], role=spec["role"],
            )
            for node_id, spec in NODE_DEFINITIONS.items()
        }

    def _configured_token(self, node_id) -> str:
        if self._tokens is not None:
            return self._tokens.get(node_id, "") or ""
        return os.environ.get(NODE_DEFINITIONS[node_id]["token_env"], "")

    def snapshot(self) -> dict:
        with self._lock:
            return {nid: node.to_dict() for nid, node in self._nodes.items()}

    def get(self, node_id):
        with self._lock:
            node = self._nodes.get(node_id)
            return node.to_dict() if node else None

    def heartbeat(self, node_id, presented_token, requested_state,
                  carrier: CarrierStatus, session_id=None) -> HeartbeatResult:
        """Validate and apply one node heartbeat; never fabricate state."""
        with self._lock:
            node = self._nodes.get(node_id)
            if node is None:
                return HeartbeatResult(False, "UNKNOWN_NODE", {})
            configured = self._configured_token(node_id)
            presented = presented_token if isinstance(presented_token, str) else ""
            if not configured or not presented or not hmac.compare_digest(
                presented, configured
            ):
                node.authenticated = False
                node.last_reason = "UNAUTHORIZED"
                return HeartbeatResult(False, "UNAUTHORIZED", node.to_dict())
            new_state = _coerce_state(requested_state)
            if new_state is None:
                node.last_reason = "INVALID_STATE"
                return HeartbeatResult(False, "INVALID_STATE", node.to_dict())
            if not validate_transition(node.state, new_state):
                node.last_reason = "INVALID_TRANSITION"
                return HeartbeatResult(
                    False, "INVALID_TRANSITION", node.to_dict())
            if new_state is NodeState.REGISTERED and not carrier.registered:
                node.last_reason = "REGISTERED_WITHOUT_CARRIER"
                return HeartbeatResult(
                    False, "REGISTERED_WITHOUT_CARRIER", node.to_dict())
            if new_state in SESSION_STATES:
                if not (carrier.registered and carrier.session_established):
                    node.last_reason = "ACTIVE_WITHOUT_CARRIER_SESSION"
                    return HeartbeatResult(
                        False, "ACTIVE_WITHOUT_CARRIER_SESSION",
                        node.to_dict())
                if (session_id and carrier.session_id
                        and session_id != carrier.session_id):
                    node.last_reason = "SESSION_ID_MISMATCH"
                    return HeartbeatResult(
                        False, "SESSION_ID_MISMATCH", node.to_dict())
            # Accepted: server-side timestamp, state, session bookkeeping.
            node.state = new_state
            node.last_seen_utc = _utc_now()
            node.last_reason = "ACCEPTED"
            if new_state in (NodeState.OFFLINE, NodeState.DISCONNECTED):
                node.authenticated = False
                node.session_id = None
            else:
                node.authenticated = True
                if new_state in SESSION_STATES:
                    node.session_id = session_id or carrier.session_id
                elif session_id:
                    node.session_id = session_id
            return HeartbeatResult(True, "ACCEPTED", node.to_dict())
