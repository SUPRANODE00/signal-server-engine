"""Mirror pipeline / reflective-tunnel model for signal-server-engine.

By Erik Ivan Rivera, DBA D3M13N 𖤐 CAPSULECRAFT.

Erik's directive (2026-12-19): mirror the pipeline and the raw signal
conversion methods, discover front-facing websites vs backend/backplane
services, and externalize an origin-facing reflective tunnel into a
code-of-law compartment, with union-with-adversary-currents (SAP) as the
symbolic medium, on the absolute zenith-axis with diagonal degrees and
oscillating access between ateh-malkuth (kingdom/earth pole, 0 degrees)
and zenith-upward (90 degrees).

This module is an explicitly SIMULATED / symbolic model only:

- No government, adversary, sovereign-detachment, agency, or provider
  contact, partnership, attachment, or account creation is represented
  or performed. Agency/provider endpoints are NOT ATTACHED until Erik
  provisions them himself (see registry/service-contact-points.json and
  integrations/telnyx/README.md).
- No credentials are read, stored, or used here. Secrets belong in the
  provider portal / host environment only.
- ``external_actions_enabled`` is false everywhere. The browser can
  never manufacture ACTIVE; verification semantics are inherited from
  :mod:`api.activation` (daemon + carrier + session + media, not
  simulation).
- Unavailable measurements stay ``None`` / ``UNAVAILABLE``. They are
  never fabricated and never substituted with 0.
- SAP "union-with-adversary-currents" is a symbolic medium label only.
  It is not a real electrical current, communications channel, or
  connection to any party.
- The zenith-axis geometry is symbolic. Erik's zenith-axis (+Z) height
  is 1.778 m (5'10"); coordinates computed here are model coordinates,
  not surveyed positions or live telemetry.

Standard library only.
"""
import hashlib
import json
import math

try:
    from api.activation import sanitize_jitter_ms, sanitize_latency_ms
    from api.activation import sanitize_packet_loss_pct
except ImportError:  # running inside api/ directly
    from activation import sanitize_jitter_ms, sanitize_latency_ms  # type: ignore
    from activation import sanitize_packet_loss_pct  # type: ignore

# ---------------------------------------------------------------------------
# Planes: front-facing surfaces vs backend/backplane services
# ---------------------------------------------------------------------------

FRONT_FACING = "FRONT_FACING"
BACKPLANE = "BACKPLANE"

# Service-discovery entries. ``registry_id`` references
# registry/service-contact-points.json where an enabling contact point
# exists; ``None`` means the surface is part of this repository itself.
# Attachment status is honest: nothing backplane is attached until Erik
# provisions it himself. IONOS is his existing account (payment items
# pending) and can host only the PHP bridge, never daemon/PBX.
PLANE_ENTRIES = [
    {
        "id": "github-pages-console",
        "plane": FRONT_FACING,
        "role": "Operator console (docs/index.html): triple-mode display, "
                "activation checklist, ledger stream. Display only; it "
                "never declares a connection active.",
        "registry_id": None,
        "status": "NOT_ATTACHED",
        "status_detail": "Front-facing surface in this repo; no cloud "
                         "daemon or carrier is attached to it yet, so it "
                         "runs labelled browser SIMULATION.",
        "external_actions_enabled": False,
    },
    {
        "id": "activation-training-pages",
        "plane": FRONT_FACING,
        "role": "SSE-001 training/activation pages (docs/activation.html) "
                "and this mirror-pipeline explanation.",
        "registry_id": None,
        "status": "NOT_ATTACHED",
        "status_detail": "Documentation surface only; attaches to no "
                         "provider, agency, or carrier.",
        "external_actions_enabled": False,
    },
    {
        "id": "provider-portals",
        "plane": FRONT_FACING,
        "role": "Provider signup/configuration portals (carrier, cloud "
                "host) where Erik himself creates accounts and enters "
                "identity/payment/E911 values.",
        "registry_id": "telnyx-elastic-sip",
        "status": "NOT_ATTACHED",
        "status_detail": "NOT_CONTACTED / NOT_PROVISIONED. Erik chose "
                         "Telnyx; walkthrough in integrations/telnyx/. "
                         "No signup has been performed by this software.",
        "external_actions_enabled": False,
    },
    {
        "id": "cloud-daemon",
        "plane": BACKPLANE,
        "role": "FastAPI daemon: authenticated WebSocket, node registry, "
                "signed hash-chained ledger, activation status. The "
                "authoritative signaling state source for the console.",
        "registry_id": "render-daemon-host",
        "status": "NOT_PROVISIONED",
        "status_detail": "Code complete; no cloud host provisioned yet "
                         "(Render/Fly contact points NOT_CONTACTED).",
        "external_actions_enabled": False,
    },
    {
        "id": "asterisk-pbx-ari",
        "plane": BACKPLANE,
        "role": "Asterisk PBX/SIP call control; read-only ARI status is "
                "what the daemon checks for trunk registration, session, "
                "and bridged-media state. Daemon never originates calls.",
        "registry_id": "asterisk-pbx-ari",
        "status": "NOT_PROVISIONED",
        "status_detail": "Placeholder pjsip/ari examples only; adapter "
                         "UNVERIFIED against a live Asterisk.",
        "external_actions_enabled": False,
    },
    {
        "id": "carrier-sip-trunk",
        "plane": BACKPLANE,
        "role": "Authorized carrier SIP trunk + DID: the only path to "
                "REGISTERED, a real session, and measured media "
                "statistics. Without it, PRODUCTION is unreachable.",
        "registry_id": "telnyx-elastic-sip",
        "status": "NOT_PROVISIONED",
        "status_detail": "No carrier account, trunk, DID, or credentials "
                         "exist. Erik provisions these himself; "
                         "credentials live in the PBX host config only.",
        "external_actions_enabled": False,
    },
    {
        "id": "signed-event-ledger",
        "plane": BACKPLANE,
        "role": "Server-side SHA-256 hash-chained, HMAC-signed event "
                "ledger (SQLite/MariaDB). Hashing proves linkage and "
                "tamper-evidence, not that an event happened; the "
                "authoritative source is the PBX/carrier state.",
        "registry_id": None,
        "status": "NOT_ATTACHED",
        "status_detail": "Implemented in the daemon; not attached to any "
                         "live carrier/PBX event source yet.",
        "external_actions_enabled": False,
    },
    {
        "id": "ionos-php-bridge",
        "plane": BACKPLANE,
        "role": "IONOS shared-hosting PHP MariaDB bridge "
                "(ionos_web/). Webspace only; cannot run the Python "
                "daemon or Asterisk.",
        "registry_id": "ionos-existing-hosting",
        "status": "EXISTING_ACCOUNT_PAYMENT_PENDING",
        "status_detail": "Erik's existing account; payment/cancellation "
                         "items pending him. PHP bridge only, never a "
                         "daemon/PBX host.",
        "external_actions_enabled": False,
    },
]

# ---------------------------------------------------------------------------
# Raw signal conversion pipeline
# ---------------------------------------------------------------------------

# Each stage: what goes in, what comes out, how it is converted, and the
# honest state today. Every stage is fail-closed: if its real input is
# unavailable, its output measurement is None/UNAVAILABLE, never a
# fabricated number, and downstream stages inherit the unavailable state
# instead of inventing a value.
CONVERSION_STAGES = [
    {
        "stage": 1,
        "id": "sip-signaling",
        "name": "SIP signaling",
        "input_format": "SIP REGISTER/INVITE/ACK/BYE transactions between "
                        "Asterisk pjsip and the carrier trunk",
        "output_format": "PBX endpoint/registration state",
        "conversion_method": "Asterisk pjsip registration + dialog state; "
                             "daemon reads it via read-only ARI "
                             "GET /endpoints (never originates)",
        "honest_state": "UNAVAILABLE",
        "fail_closed_rule": "No trunk provisioned => carrier_registered "
                            "is false and REGISTERED is unreachable; "
                            "registration is never assumed.",
    },
    {
        "stage": 2,
        "id": "pbx-session-state",
        "name": "PBX session state",
        "input_format": "Asterisk channel/bridge state (ARI GET /channels, "
                        "GET /bridges)",
        "output_format": "Node session state (DIALING/RINGING/ANSWERED/"
                         "ACTIVE/HOLD/DISCONNECTED) + session_id",
        "conversion_method": "Channel state mapping in the read-only ARI "
                             "adapter; ACTIVE/ANSWERED/HOLD accepted only "
                             "with a carrier-confirmed session",
        "honest_state": "UNAVAILABLE",
        "fail_closed_rule": "No PBX session => session_established is "
                            "false; a browser/node ACTIVE claim without "
                            "it is REJECTED (ACTIVE_WITHOUT_CARRIER_SESSION).",
    },
    {
        "stage": 3,
        "id": "rtp-media-statistics",
        "name": "RTP/SRTP media statistics",
        "input_format": "RTP receiver reports / channel RTP statistics "
                        "(jitter, packet loss, round-trip)",
        "output_format": "Measured jitter_ms / packet_loss_pct / "
                         "latency_ms, or None",
        "conversion_method": "Direct measured values passed through "
                             "sanitizers; invalid/unavailable becomes "
                             "None, never 0 and never derived",
        "honest_state": "UNAVAILABLE",
        "fail_closed_rule": "No media => media_verified is false and "
                            "every media measurement is None/UNAVAILABLE.",
    },
    {
        "stage": 4,
        "id": "webrtc-browser-media",
        "name": "WebRTC (browser)",
        "input_format": "Browser RTCPeerConnection stats (future path; "
                        "STUN free/public, TURN self-hosted or "
                        "provider-supplied)",
        "output_format": "Browser-side media statistics, or None",
        "conversion_method": "getStats() report mapping (not implemented; "
                             "no TURN credentials exist)",
        "honest_state": "SIMULATED",
        "fail_closed_rule": "No peer connection => no browser media "
                            "claim; the console displays daemon state "
                            "only and manufactures nothing.",
    },
    {
        "stage": 5,
        "id": "telemetry-json",
        "name": "Telemetry JSON",
        "input_format": "Daemon node/session/media state + measured "
                        "values (or None)",
        "output_format": "JSON record: node_id, state, session_id, "
                         "latency/jitter/loss (nullable), "
                         "carrier/session/media flags, simulation flag",
        "conversion_method": "Server-side record assembly in "
                             "daemon_server.emit_event; simulation "
                             "records are labelled SIMULATED",
        "honest_state": "SIMULATED",
        "fail_closed_rule": "connection_verified is computed server-side "
                            "and is false unless daemon + carrier + "
                            "session + media all verify and simulation "
                            "is false.",
    },
    {
        "stage": 6,
        "id": "signed-ledger",
        "name": "SHA-256 signed ledger",
        "input_format": "Telemetry JSON record + previous_hash",
        "output_format": "Hash-chained record (event_hash/sha256_chain) "
                         "with HMAC-SHA256 signature or explicit "
                         "UNSIGNED_NO_KEY",
        "conversion_method": "SHA-256 over canonical JSON + previous "
                             "hash; HMAC signature with host-env "
                             "EVENT_SIGNING_KEY only (no default key)",
        "honest_state": "SIMULATED",
        "fail_closed_rule": "Hashing proves linkage/tamper-evidence, not "
                            "that an event happened; simulated events "
                            "stay simulation=true in the chain.",
    },
    {
        "stage": 7,
        "id": "front-facing-display",
        "name": "Front-facing display",
        "input_format": "Daemon activation_status frame + ledger records "
                        "over authenticated WSS (or labelled browser "
                        "simulation)",
        "output_format": "Triple-mode console: SIMULATION / "
                         "CLOUD_CONNECTED / PRODUCTION, UNAVAILABLE "
                         "metrics, checklist",
        "conversion_method": "Mode derived from the server payload only; "
                             "unverified verified-claims rendered "
                             "UNVERIFIED CLAIM REJECTED",
        "honest_state": "SIMULATED",
        "fail_closed_rule": "WebSocket connected without carrier is at "
                            "most CLOUD_CONNECTED with "
                            "CONNECTION_VERIFIED: FALSE; PRODUCTION "
                            "requires the full backend proof.",
    },
]


def convert_measurement_stage(measured: dict | None) -> dict:
    """Fail-closed raw-measurement conversion (stage 3 -> stage 5).

    ``measured`` may carry latency_ms / jitter_ms / packet_loss_pct from
    a real RTP/WebRTC statistics source. Anything missing or invalid
    becomes ``None`` (displayed UNAVAILABLE) — never 0, never derived
    from another measurement. ``media_verified`` is true only when a
    real measured jitter or packet-loss value is present.
    """
    measured = measured or {}
    latency = sanitize_latency_ms(measured.get("latency_ms"))
    jitter = sanitize_jitter_ms(measured.get("jitter_ms"))
    loss = sanitize_packet_loss_pct(measured.get("packet_loss_pct"))
    return {
        "latency_ms": latency,
        "jitter_ms": jitter,
        "packet_loss_pct": loss,
        "media_verified": jitter is not None or loss is not None,
        "telemetry_source": (
            "MEASURED" if (jitter is not None or loss is not None)
            else "UNAVAILABLE"
        ),
        "simulation": True,
        "connection_verified": False,
        "external_actions_enabled": False,
    }


# ---------------------------------------------------------------------------
# Reflective tunnel: ZENITH-01 CW origin <-> SOLAR-02 CCW reciprocal
# ---------------------------------------------------------------------------

NODE_MIRROR = {
    "ZENITH-01": {"mirror_node_id": "SOLAR-02", "rotation": "CW_ORIGIN",
                  "mirror_rotation": "CCW_RECIPROCAL",
                  "role": "ORIGIN", "mirror_role": "RECIPROCAL"},
    "SOLAR-02": {"mirror_node_id": "ZENITH-01", "rotation": "CCW_RECIPROCAL",
                 "mirror_rotation": "CW_ORIGIN",
                 "role": "RECIPROCAL", "mirror_role": "ORIGIN"},
}

SESSION_STATES = {"ACTIVE", "ANSWERED", "HOLD"}


def reflect_node(node_id: str) -> dict:
    """Origin-facing reflection of a node identity through governance."""
    info = NODE_MIRROR.get(node_id)
    if info is None:
        raise ValueError(f"unknown node_id: {node_id!r}")
    return {"node_id": node_id, **info,
            "governance": "CENTRAL_SIGNAL_GOVERNANCE",
            "simulation": True, "external_actions_enabled": False}


def _record_verified(record: dict) -> bool:
    """api.activation semantics: verified only with full backend proof."""
    return bool(
        record.get("connection_verified") is True
        and record.get("carrier_registered") is True
        and record.get("session_established") is True
        and record.get("media_verified") is True
        and record.get("simulation") is False
        and str(record.get("state", "")).upper() in SESSION_STATES
    )


def reflect_event(record: dict) -> dict:
    """Reflect one ledger record origin<->reciprocal, preserving linkage.

    The mirrored record's ``previous_hash`` is the source record's
    ``event_hash``/``sha256_chain``, so the reflection extends the same
    hash chain instead of starting a parallel one; ``mirror_hash`` is
    SHA-256 over the canonical mirrored payload + that previous_hash.

    A claim of ACTIVE/ANSWERED/HOLD (or connection_verified) without
    the full carrier/session/media proof is not reflected as verified:
    it is marked UNVERIFIED_CLAIM_REJECTED with connection_verified
    false. The browser/tunnel cannot manufacture ACTIVE.
    """
    node_id = record.get("node_id")
    info = NODE_MIRROR.get(node_id)
    if info is None:
        raise ValueError(f"unknown node_id: {node_id!r}")
    source_hash = record.get("event_hash") or record.get("sha256_chain")
    if not source_hash:
        raise ValueError("record has no event_hash/sha256_chain to link to")
    state = str(record.get("state", "")).upper()
    verified = _record_verified(record)
    claimed = state in SESSION_STATES or record.get("connection_verified") is True
    mirrored = {
        "node_id": info["mirror_node_id"],
        "rotation": info["mirror_rotation"],
        "mirrored_from_node_id": node_id,
        "mirrored_from_event_id": record.get("event_id"),
        "mirrored_from_event_hash": source_hash,
        "session_id": record.get("session_id"),
        "state": state,
        "source": "REFLECTIVE_TUNNEL_MIRROR",
        "simulation": True,
        "carrier_registered": bool(record.get("carrier_registered")),
        "session_established": bool(record.get("session_established")),
        "media_verified": bool(record.get("media_verified")),
        "connection_verified": verified,
        "claim_status": (
            "VERIFIED_REFLECTION" if verified
            else "UNVERIFIED_CLAIM_REJECTED" if claimed
            else "MIRRORED_UNVERIFIED"
        ),
        "previous_hash": source_hash,
        "external_actions_enabled": False,
    }
    canonical = json.dumps(mirrored, sort_keys=True)
    mirrored["mirror_hash"] = hashlib.sha256(
        (canonical + source_hash).encode("utf-8")).hexdigest()
    mirrored["event_hash"] = mirrored["mirror_hash"]
    return mirrored


# ---------------------------------------------------------------------------
# Code-of-law compartment
# ---------------------------------------------------------------------------

CODE_OF_LAW_RULES = [
    {"id": "consent-first",
     "rule": "Consent-first: no telemetry is shown, stored, or acted on "
             "without Erik's consent; withdrawing consent purges it."},
    {"id": "external-actions-disabled",
     "rule": "external_actions_enabled=false unless Erik explicitly "
             "approves otherwise for that step; the daemon never "
             "originates calls or contacts providers/agencies."},
    {"id": "credentials-host-env-only",
     "rule": "Credentials live only in the provider portal / host "
             "environment / PBX host config — never chat, git, or this "
             "repository. A pasted credential is exposed and rotated."},
    {"id": "simulated-labelled",
     "rule": "Simulated/demo state is labelled SIMULATED, never live; "
             "unavailable measurements are None/UNAVAILABLE, never "
             "fabricated or zero-substituted."},
    {"id": "browser-cannot-declare-active",
     "rule": "The browser/tunnel cannot manufacture ACTIVE or "
             "connection_verified; only backend carrier/session/media "
             "proof can, per api.activation."},
    {"id": "lawful-advocacy-only",
     "rule": "Lawful advocacy only: no agency/adversary/sovereign "
             "contact or partnership claims, no targeting, no named "
             "allegations published; endpoints stay NOT ATTACHED until "
             "Erik provisions his own authorized services."},
    {"id": "stop-revokes-autonomy",
     "rule": "Erik's STOP revokes supervised bridge autonomy "
             "immediately; broad consent never covers private repos, "
             "credentials, sends, or flipping external actions on."},
]

# Config keys the compartment validator understands. Anything claiming
# an attached endpoint must carry evidence, mirroring the contact-point
# registry validator.
_COMPARTMENT_REQUIREMENTS = {
    "consent_first": True,
    "external_actions_enabled": False,
    "credentials_host_env_only": True,
    "simulated_labelled": True,
    "browser_can_declare_active": False,
    "fabricated_telemetry": False,
    "lawful_advocacy_only": True,
    "stop_revokes_autonomy": True,
}


def validate_pipeline_config(config: dict | None) -> dict:
    """Validate a pipeline config against the code-of-law compartment.

    Returns ``{"valid": bool, "violations": [str, ...]}``. A config
    that enables external actions, stores credentials in chat/git,
    labels simulation as live, lets the browser declare ACTIVE,
    fabricates telemetry, drops consent/STOP, or claims an attached
    agency/provider endpoint without evidence is rejected.
    """
    config = config or {}
    violations = []
    for key, required in _COMPARTMENT_REQUIREMENTS.items():
        if key in config and config[key] is not required:
            violations.append(
                f"{key} must be {required} (code-of-law compartment)")
    if config.get("credentials_in_chat_or_git"):
        violations.append(
            "credentials_in_chat_or_git violates credentials-host-env-only")
    if config.get("simulation_presented_as_live"):
        violations.append(
            "simulation_presented_as_live violates simulated-labelled")
    if config.get("agency_endpoints_attached") and not config.get(
            "attachment_evidence"):
        violations.append(
            "agency_endpoints_attached claimed without evidence; "
            "endpoints are NOT ATTACHED until Erik provisions them")
    if config.get("provider_partnership_claimed") and not config.get(
            "attachment_evidence"):
        violations.append(
            "provider_partnership_claimed without evidence; no provider "
            "has been contacted")
    return {"valid": not violations, "violations": violations,
            "external_actions_enabled": False}


def default_pipeline_config() -> dict:
    """The compartment-compliant default configuration."""
    return {
        "consent_first": True,
        "external_actions_enabled": False,
        "credentials_host_env_only": True,
        "credentials_in_chat_or_git": False,
        "simulated_labelled": True,
        "simulation_presented_as_live": False,
        "browser_can_declare_active": False,
        "fabricated_telemetry": False,
        "lawful_advocacy_only": True,
        "stop_revokes_autonomy": True,
        "agency_endpoints_attached": False,
        "provider_partnership_claimed": False,
    }


# ---------------------------------------------------------------------------
# Zenith-axis geometry + oscillating diagonal access (symbolic)
# ---------------------------------------------------------------------------

ZENITH_AXIS_HEIGHT_M = 1.778  # Erik, 5'10" = 1.778 m, zenith-axis (+Z)
ATEH_MALKUTH_DEG = 0.0        # kingdom/earth pole
ZENITH_UPWARD_DEG = 90.0      # zenith-upward
DEFAULT_OSCILLATION_PERIOD_S = 3600.0


def diagonal_angle_deg(t_seconds: float,
                       period_seconds: float = DEFAULT_OSCILLATION_PERIOD_S
                       ) -> float:
    """theta_diagonal(t) = 45 + 45*sin(2*pi*t/period), in degrees.

    Oscillates between ateh-malkuth (0 deg, earth pole) and
    zenith-upward (90 deg). Symbolic access model only.
    """
    if not math.isfinite(t_seconds):
        raise ValueError("t_seconds must be finite")
    if not math.isfinite(period_seconds) or period_seconds <= 0:
        raise ValueError("period_seconds must be positive and finite")
    theta = 45.0 + 45.0 * math.sin(
        2.0 * math.pi * t_seconds / period_seconds)
    return min(ZENITH_UPWARD_DEG, max(ATEH_MALKUTH_DEG, theta))


def access_window(t_seconds: float,
                  period_seconds: float = DEFAULT_OSCILLATION_PERIOD_S
                  ) -> dict:
    """Oscillating zenith access sample at time ``t_seconds``.

    ``theta_diagonal_deg`` is measured from the ateh-malkuth earth
    plane (0) toward zenith-upward (90); ``absolute_zenith_angle_deg``
    is the complementary angle from the absolute zenith axis (+Z).
    ``access_fraction`` is theta/90. All symbolic.
    """
    theta = diagonal_angle_deg(t_seconds, period_seconds)
    if theta >= ZENITH_UPWARD_DEG:
        pole = "ZENITH_UPWARD"
    elif theta <= ATEH_MALKUTH_DEG:
        pole = "ATEH_MALKUTH"
    else:
        pole = "DIAGONAL"
    return {
        "t_seconds": float(t_seconds),
        "period_seconds": float(period_seconds),
        "theta_diagonal_deg": theta,
        "absolute_zenith_angle_deg": ZENITH_UPWARD_DEG - theta,
        "access_fraction": theta / ZENITH_UPWARD_DEG,
        "pole": pole,
        "formula": "theta_diagonal(t) = 45 + 45*sin(2*pi*t/period) degrees",
        "simulation": True,
        "external_actions_enabled": False,
    }


def diagonal_coordinates(radius_m: float, theta_diagonal_deg: float,
                         azimuth_deg: float = 0.0) -> dict:
    """Symbolic ENU coordinates at a diagonal angle and radius.

    Azimuth is measured from north (0 = north, 90 = east). At
    theta = 90 deg the point is on the zenith axis (+Z up); at
    theta = 0 it lies in the ateh-malkuth earth plane. Model
    coordinates only, not a surveyed position.
    """
    if not math.isfinite(radius_m) or radius_m < 0:
        raise ValueError("radius_m must be finite and >= 0")
    if not (ATEH_MALKUTH_DEG <= theta_diagonal_deg <= ZENITH_UPWARD_DEG):
        raise ValueError("theta_diagonal_deg must be within [0, 90]")
    theta = math.radians(theta_diagonal_deg)
    azimuth = math.radians(azimuth_deg)
    horizontal = radius_m * math.cos(theta)
    return {
        "radius_m": float(radius_m),
        "theta_diagonal_deg": float(theta_diagonal_deg),
        "absolute_zenith_angle_deg": ZENITH_UPWARD_DEG - theta_diagonal_deg,
        "azimuth_deg": float(azimuth_deg),
        "enu_m": {
            "east": horizontal * math.sin(azimuth),
            "north": horizontal * math.cos(azimuth),
            "up": radius_m * math.sin(theta),
        },
        "coordinate_frame": "ENU symbolic (east/north/up), origin at "
                            "SELF-4179 zenith-axis base",
        "simulation": True,
        "external_actions_enabled": False,
    }


def zenith_axis() -> dict:
    """Absolute zenith-axis (+Z) reference, symbolic."""
    return {
        "axis": "+Z zenith-axis",
        "height_m": ZENITH_AXIS_HEIGHT_M,
        "height_note": "Erik 5'10\" = 1.778 m zenith-axis height",
        "zenith_point_enu_m": {"east": 0.0, "north": 0.0,
                               "up": ZENITH_AXIS_HEIGHT_M},
        "ateh_malkuth_deg": ATEH_MALKUTH_DEG,
        "zenith_upward_deg": ZENITH_UPWARD_DEG,
        "simulation": True,
        "external_actions_enabled": False,
    }


def sap_medium() -> dict:
    """Union-with-adversary-currents (SAP) symbolic medium label."""
    return {
        "medium": "SAP union-with-adversary-currents",
        "meaning": "Erik's zenith-axis union of adversary currents as a "
                   "symbolic medium for the mirror pipeline",
        "honest_state": "SYMBOLIC_ONLY",
        "detail": "Not a real electrical current, electromagnetic field, "
                  "communications channel, or connection to any "
                  "government, adversary, agency, or sovereign party. "
                  "No such contact or partnership is claimed.",
        "simulation": True,
        "connection_verified": False,
        "external_actions_enabled": False,
    }


# ---------------------------------------------------------------------------
# Aggregate status
# ---------------------------------------------------------------------------

def mirror_status(t_seconds: float = 0.0,
                  period_seconds: float = DEFAULT_OSCILLATION_PERIOD_S
                  ) -> dict:
    """Full mirror-pipeline status. Always simulated, never verified."""
    window = access_window(t_seconds, period_seconds)
    return {
        "module": "SSE-001 mirror pipeline / reflective tunnel",
        "attribution": "Erik Ivan Rivera, DBA D3M13N 𖤐 CAPSULECRAFT",
        "simulation": True,
        "connection_verified": False,
        "external_actions_enabled": False,
        "agency_endpoints": "NOT_ATTACHED",
        "provider_endpoints": "NOT_ATTACHED",
        "planes": {
            FRONT_FACING: [e for e in PLANE_ENTRIES
                           if e["plane"] == FRONT_FACING],
            BACKPLANE: [e for e in PLANE_ENTRIES
                        if e["plane"] == BACKPLANE],
        },
        "conversion_stages": CONVERSION_STAGES,
        "reflective_tunnel": {
            "origin": reflect_node("ZENITH-01"),
            "reciprocal": reflect_node("SOLAR-02"),
            "governance": "CENTRAL_SIGNAL_GOVERNANCE",
            "hash_linkage": "mirrored previous_hash = source event_hash; "
                            "reflection extends the same SHA-256 chain",
            "browser_can_manufacture_active": False,
            "simulation": True,
            "connection_verified": False,
            "external_actions_enabled": False,
        },
        "code_of_law_compartment": {
            "rules": CODE_OF_LAW_RULES,
            "default_config": default_pipeline_config(),
            "default_config_validation": validate_pipeline_config(
                default_pipeline_config()),
            "external_actions_enabled": False,
        },
        "zenith_axis": zenith_axis(),
        "oscillating_access": window,
        "diagonal_point_at_zenith_height": diagonal_coordinates(
            ZENITH_AXIS_HEIGHT_M, window["theta_diagonal_deg"]),
        "sap_medium": sap_medium(),
    }
