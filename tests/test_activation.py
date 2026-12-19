"""SSE-001 activation tests (Phase A+B + Phase C read-only scaffolding).

Covers mode derivation, the mandatory negative test at daemon level,
state transitions, event signing, telemetry null handling, carrier
adapter fail-closed behavior, node registry auth/gating, ledger new
fields + legacy verification, WS tickets, stricter observe semantics,
the frontend guard strings, and the enabling service contact points
registry. No external calls: ARI urlopen is mocked.
"""
import asyncio
import hashlib
import json
import os
import sqlite3
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp()
os.environ.setdefault("LEDGER_PATH", os.path.join(_tmp, "ledger.jsonl"))
os.environ.setdefault("LEDGER_DB_PATH", os.path.join(_tmp, "ledger.db"))

import api.activation as act  # noqa: E402
import api.daemon_server as daemon  # noqa: E402
from api.daemon_server import NodeHeartbeat, ObservedEvent, SignalServerEngine  # noqa: E402
from api.service_contact_points import (  # noqa: E402
    cheapest_path_estimate,
    load_registry,
    summary_counts,
    validate_registry,
)
from api.storage_ledger import PersistentLedger  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")

FULL_CARRIER = act.CarrierStatus(
    configured=True, registered=True, session_established=True,
    media_verified=True, source="FAKE_CARRIER", detail="test double",
    session_id="CHAN-1",
)
NO_CARRIER = act.CarrierStatus()


class FakeAdapter:
    def __init__(self, status):
        self._status = status

    def status(self):
        return self._status


class ModeDerivationTests(unittest.TestCase):
    def test_production_requires_everything(self):
        snap = act.VerificationSnapshot(
            daemon_authenticated=True, carrier_registered=True,
            session_established=True, media_verified=True, simulation=False)
        self.assertTrue(snap.connection_verified)
        self.assertEqual(act.derive_mode(snap), act.OperatingMode.PRODUCTION)

    def test_each_missing_check_blocks_production(self):
        base = dict(daemon_authenticated=True, carrier_registered=True,
                    session_established=True, media_verified=True,
                    simulation=False)
        for field_name in base:
            values = dict(base)
            values[field_name] = field_name == "simulation"
            snap = act.VerificationSnapshot(**values)
            self.assertFalse(snap.connection_verified, field_name)
            self.assertNotEqual(act.derive_mode(snap),
                                act.OperatingMode.PRODUCTION, field_name)

    def test_ws_connected_no_carrier_is_cloud_connected_not_production(self):
        # SSE-001 Module 08: WebSocket connected, no carrier.
        snap = act.VerificationSnapshot(
            daemon_authenticated=True, carrier_registered=False,
            session_established=False, media_verified=False, simulation=False)
        self.assertEqual(act.derive_mode(snap),
                         act.OperatingMode.CLOUD_CONNECTED)
        self.assertFalse(snap.connection_verified)

    def test_unauthenticated_is_simulation(self):
        snap = act.VerificationSnapshot(
            daemon_authenticated=False, carrier_registered=True,
            session_established=True, media_verified=True, simulation=False)
        self.assertEqual(act.derive_mode(snap), act.OperatingMode.SIMULATION)
        self.assertFalse(snap.connection_verified)


class TransitionTests(unittest.TestCase):
    def test_valid_flow(self):
        flow = ["OFFLINE", "CONNECTING", "REGISTERED", "IDLE", "DIALING",
                "RINGING", "ANSWERED", "ACTIVE", "HOLD", "ACTIVE",
                "DISCONNECTED", "OFFLINE"]
        for old, new in zip(flow, flow[1:]):
            self.assertTrue(act.validate_transition(old, new), (old, new))

    def test_same_state_heartbeat_allowed(self):
        for state in act.NodeState:
            self.assertTrue(act.validate_transition(state, state))

    def test_invalid_transitions(self):
        for old, new in [("OFFLINE", "ACTIVE"), ("OFFLINE", "REGISTERED"),
                         ("IDLE", "ACTIVE"), ("ACTIVE", "DIALING"),
                         ("UNAUTHORIZED", "ACTIVE"), ("BOGUS", "IDLE"),
                         ("IDLE", "BOGUS")]:
            self.assertFalse(act.validate_transition(old, new), (old, new))


class SigningTests(unittest.TestCase):
    def test_sign_and_verify(self):
        rec = {"event_id": "CALL-000001", "state": "ACTIVE"}
        act.apply_signature(rec, "test-key")
        self.assertEqual(rec["signature_status"], "SIGNED_HMAC_SHA256")
        self.assertTrue(act.verify_event_signature(rec, "test-key"))

    def test_tamper_fails(self):
        rec = {"event_id": "CALL-000001", "state": "IDLE"}
        act.apply_signature(rec, "test-key")
        rec["state"] = "ACTIVE"
        self.assertFalse(act.verify_event_signature(rec, "test-key"))
        self.assertFalse(act.verify_event_signature(rec, "wrong-key"))

    def test_unsigned_without_key_is_explicit(self):
        rec = {"event_id": "CALL-000001"}
        act.apply_signature(rec, "")
        self.assertIsNone(rec["signature"])
        self.assertEqual(rec["signature_status"], "UNSIGNED_NO_KEY")
        self.assertFalse(act.verify_event_signature(rec, ""))


class TelemetryTests(unittest.TestCase):
    def test_unavailable_stays_none_never_zero(self):
        self.assertIsNone(act.sanitize_latency_ms(None))
        self.assertIsNone(act.sanitize_jitter_ms(None))
        self.assertIsNone(act.sanitize_packet_loss_pct(None))

    def test_invalid_rejected_as_none(self):
        for bad in (-1, float("nan"), float("inf"), "abc", True, 10 ** 9):
            self.assertIsNone(act.sanitize_latency_ms(bad), bad)
        self.assertIsNone(act.sanitize_packet_loss_pct(100.1))

    def test_measured_values_kept(self):
        self.assertEqual(act.sanitize_latency_ms(14.8), 14.8)
        self.assertEqual(act.sanitize_packet_loss_pct(0.0), 0.0)  # measured 0%
        # Legacy 0 ms latency/jitter is the unavailable sentinel, not data.
        self.assertIsNone(act.sanitize_latency_ms(0))
        self.assertIsNone(act.sanitize_jitter_ms(0.0))


class CarrierAdapterTests(unittest.TestCase):
    def test_unavailable_fail_closed(self):
        status = act.UnavailableCarrierAdapter().status()
        self.assertFalse(status.configured)
        self.assertFalse(status.registered)
        self.assertFalse(status.session_established)
        self.assertFalse(status.media_verified)
        self.assertEqual(status.source, "NOT_CONFIGURED")

    def test_ari_unconfigured_fail_closed(self):
        status = act.AsteriskAriAdapter(base_url="").status()
        self.assertFalse(status.registered)
        self.assertEqual(status.source, "NOT_CONFIGURED")

    def test_ari_error_fail_closed(self):
        adapter = act.AsteriskAriAdapter(
            base_url="https://pbx.example.com:8089/ari",
            username="u", password="p", trunk_endpoint="trunk")
        with mock.patch("api.activation.urllib.request.urlopen",
                        side_effect=OSError("unreachable")):
            status = adapter.status()
        self.assertTrue(status.configured)
        self.assertFalse(status.registered)
        self.assertFalse(status.session_established)
        self.assertFalse(status.media_verified)
        self.assertIn("CARRIER_UNAVAILABLE", status.detail)

    def test_ari_registered_session_media_via_bridge(self):
        adapter = act.AsteriskAriAdapter(
            base_url="https://pbx.example.com:8089/ari",
            username="u", password="p", trunk_endpoint="trunk")
        responses = {
            "/endpoints/PJSIP/trunk": {"state": "online"},
            "/channels": [{"id": "CHAN-1", "state": "Up"}],
            "/bridges": [{"channels": ["CHAN-1", "CHAN-2"]}],
        }
        seen_methods = []

        class FakeResponse:
            def __init__(self, payload):
                self._payload = payload

            def read(self):
                return json.dumps(self._payload).encode()

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

        def fake_urlopen(request, timeout=None):
            seen_methods.append(request.get_method())
            for path, payload in responses.items():
                if request.full_url.endswith(path):
                    return FakeResponse(payload)
            raise AssertionError(request.full_url)

        with mock.patch("api.activation.urllib.request.urlopen", fake_urlopen):
            status = adapter.status()
        self.assertTrue(status.registered)
        self.assertTrue(status.session_established)
        self.assertTrue(status.media_verified)
        self.assertEqual(status.session_id, "CHAN-1")
        # Read-only: every ARI request was a GET; no originate, ever.
        self.assertEqual(seen_methods, ["GET", "GET", "GET"])

    def test_ari_lone_up_channel_does_not_verify_media(self):
        adapter = act.AsteriskAriAdapter(
            base_url="https://pbx.example.com:8089/ari",
            username="u", password="p", trunk_endpoint="trunk")
        payloads = iter([
            {"state": "online"},
            [{"id": "CHAN-1", "state": "Up"}],
            [],
        ])

        class FakeResponse:
            def __init__(self, payload):
                self._payload = payload

            def read(self):
                return json.dumps(self._payload).encode()

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

        with mock.patch("api.activation.urllib.request.urlopen",
                        lambda req, timeout=None: FakeResponse(next(payloads))):
            status = adapter.status()
        self.assertTrue(status.session_established)
        self.assertFalse(status.media_verified)


class NodeRegistryTests(unittest.TestCase):
    def setUp(self):
        self.registry = act.NodeRegistry(
            tokens={"ZENITH-01": "z-token", "SOLAR-02": "s-token"})

    def _walk(self, node, token, states, carrier=NO_CARRIER):
        result = None
        for state in states:
            result = self.registry.heartbeat(node, token, state, carrier)
            self.assertTrue(result.accepted, (state, result.reason))
        return result

    def test_defaults_offline(self):
        snap = self.registry.snapshot()
        self.assertEqual(snap["ZENITH-01"]["state"], "OFFLINE")
        self.assertEqual(snap["ZENITH-01"]["rotation"], "CW_ORIGIN")
        self.assertEqual(snap["SOLAR-02"]["rotation"], "CCW_RECIPROCAL")
        self.assertFalse(snap["ZENITH-01"]["authenticated"])

    def test_wrong_or_missing_token_unauthorized(self):
        for token in (None, "", "wrong", "s-token"):
            result = self.registry.heartbeat(
                "ZENITH-01", token, "CONNECTING", NO_CARRIER)
            self.assertFalse(result.accepted)
            self.assertEqual(result.reason, "UNAUTHORIZED")
        self.assertEqual(
            self.registry.snapshot()["ZENITH-01"]["state"], "OFFLINE")

    def test_unconfigured_token_unauthorized(self):
        registry = act.NodeRegistry(tokens={})
        result = registry.heartbeat("ZENITH-01", "anything", "CONNECTING",
                                    NO_CARRIER)
        self.assertEqual(result.reason, "UNAUTHORIZED")

    def test_active_rejected_without_carrier_session(self):
        self._walk("ZENITH-01", "z-token", ["CONNECTING", "IDLE", "DIALING",
                                            "RINGING"])
        result = self.registry.heartbeat("ZENITH-01", "z-token", "ACTIVE",
                                         NO_CARRIER)
        self.assertFalse(result.accepted)
        self.assertEqual(result.reason, "ACTIVE_WITHOUT_CARRIER_SESSION")
        self.assertEqual(
            self.registry.snapshot()["ZENITH-01"]["state"], "RINGING")

    def test_registered_rejected_without_carrier(self):
        self._walk("SOLAR-02", "s-token", ["CONNECTING"])
        result = self.registry.heartbeat("SOLAR-02", "s-token", "REGISTERED",
                                         NO_CARRIER)
        self.assertEqual(result.reason, "REGISTERED_WITHOUT_CARRIER")

    def test_active_accepted_only_with_carrier_session(self):
        self._walk("ZENITH-01", "z-token",
                   ["CONNECTING", "REGISTERED", "IDLE", "DIALING", "RINGING"],
                   carrier=FULL_CARRIER)
        result = self.registry.heartbeat(
            "ZENITH-01", "z-token", "ACTIVE", FULL_CARRIER,
            session_id="CHAN-1")
        self.assertTrue(result.accepted)
        self.assertTrue(result.node["authenticated"])
        self.assertEqual(result.node["session_id"], "CHAN-1")
        self.assertIsNotNone(result.node["last_seen_utc"])

    def test_session_id_mismatch_rejected(self):
        self._walk("ZENITH-01", "z-token",
                   ["CONNECTING", "REGISTERED", "IDLE", "DIALING", "RINGING"],
                   carrier=FULL_CARRIER)
        result = self.registry.heartbeat(
            "ZENITH-01", "z-token", "ACTIVE", FULL_CARRIER,
            session_id="CHAN-OTHER")
        self.assertEqual(result.reason, "SESSION_ID_MISMATCH")

    def test_invalid_transition_rejected(self):
        result = self.registry.heartbeat("ZENITH-01", "z-token", "ACTIVE",
                                         FULL_CARRIER)
        self.assertEqual(result.reason, "INVALID_TRANSITION")


class EngineActivationTests(unittest.TestCase):
    """Daemon-level behavior with a temp ledger; route coroutines called
    directly like the existing tests (no TestClient dependency)."""

    ENV_KEYS = ("OBSERVE_TOKEN", "CAPSULECRAFT_INGEST_TOKEN",
                "DAEMON_ACCESS_TOKEN", "EVENT_SIGNING_KEY",
                "ZENITH01_NODE_TOKEN", "SOLAR02_NODE_TOKEN", "ARI_BASE_URL")

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.engine = SignalServerEngine(
            log_path=os.path.join(self.tmp.name, "ledger.jsonl"),
            db_path=os.path.join(self.tmp.name, "ledger.db"))
        self._saved_engine = daemon.engine
        daemon.engine = self.engine
        self._saved_env = {k: os.environ.get(k) for k in self.ENV_KEYS}
        for key in self.ENV_KEYS:
            os.environ.pop(key, None)

    def tearDown(self):
        daemon.engine = self._saved_engine
        for key, value in self._saved_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        self.tmp.cleanup()

    def test_simulation_record_fields(self):
        rec = self.engine.emit_event("ZENITH-01", "CW_ORIGIN", "ACTIVE",
                                     "SIMULATION_ENGINE", 11.4, True)
        self.assertTrue(rec["simulation"])
        self.assertFalse(rec["connection_verified"])
        self.assertFalse(rec["carrier_registered"])
        self.assertEqual(rec["telemetry_source"], "SIMULATED")
        self.assertEqual(rec["previous_hash"], "0" * 64)
        self.assertEqual(rec["event_hash"], rec["sha256_chain"])
        self.assertEqual(rec["signature_status"], "UNSIGNED_NO_KEY")
        self.assertIsNone(rec["signature"])

    def test_observed_null_telemetry_never_zero_or_derived(self):
        rec = self.engine.emit_event(
            "ANDROID-EDGE-01", "DEVICE_OBSERVER", "ACTIVE",
            "ANDROID_TELECOM_OBSERVER", None, False, simulation=False)
        self.assertIsNone(rec["latency_ms"])
        self.assertIsNone(rec["jitter_ms"])  # never latency*0.14 here
        self.assertIsNone(rec["packet_loss_pct"])  # never 0.0 substitute
        self.assertEqual(rec["telemetry_source"], "UNAVAILABLE")
        stored = self.engine.ledger.fetch_recent(limit=1)[0]
        self.assertIsNone(stored["jitter_ms"])
        self.assertIsNone(stored["packet_loss_pct"])
        self.assertTrue(self.engine.ledger.verify_integrity()["valid"])

    def test_negative_claim_rejected_at_daemon_level(self):
        # SSE-001 mandatory negative test: claim verified ACTIVE with no
        # carrier behind it; the record must not verify.
        rec = self.engine.emit_event(
            "ZENITH-01", "CW_ORIGIN", "ACTIVE", "NODE_HEARTBEAT", 5.0, True,
            simulation=False, carrier_registered=False,
            session_established=False, media_verified=False)
        self.assertFalse(rec["connection_verified"])

    def test_signed_record_when_key_configured(self):
        os.environ["EVENT_SIGNING_KEY"] = "unit-test-key"
        rec = self.engine.emit_event("ZENITH-01", "CW_ORIGIN", "IDLE")
        self.assertEqual(rec["signature_status"], "SIGNED_HMAC_SHA256")
        self.assertTrue(act.verify_event_signature(rec, "unit-test-key"))

    def test_observe_token_alone_does_not_verify(self):
        os.environ["OBSERVE_TOKEN"] = "server-secret"
        obs = ObservedEvent(state="ACTIVE", connection_verified=True)
        rec = asyncio.run(daemon.ingest_observed(
            obs, x_observe_token="server-secret"))
        self.assertFalse(rec["connection_verified"])
        self.assertEqual(rec["source"], "ANDROID_TELECOM_OBSERVER")
        self.assertIsNone(rec["jitter_ms"])

    def test_observe_verifies_only_with_full_carrier(self):
        os.environ["OBSERVE_TOKEN"] = "server-secret"
        self.engine.carrier_adapter = FakeAdapter(FULL_CARRIER)
        obs = ObservedEvent(state="ACTIVE", connection_verified=True,
                            session_id="CHAN-1", jitter_ms=2.0,
                            packet_loss_pct=0.5)
        rec = asyncio.run(daemon.ingest_observed(
            obs, x_observe_token="server-secret"))
        self.assertTrue(rec["connection_verified"])
        self.assertTrue(rec["carrier_registered"])
        self.assertEqual(rec["jitter_ms"], 2.0)
        self.assertEqual(rec["telemetry_source"], "MEASURED")

    def test_activation_status_modes_and_checklist(self):
        os.environ["DAEMON_ACCESS_TOKEN"] = "daemon-secret"
        anon = asyncio.run(daemon.activation_status())
        self.assertEqual(anon["mode"], "SIMULATION")
        self.assertFalse(anon["connection_verified"])
        self.assertTrue(anon["checklist"]["cloud_daemon_running"])
        self.assertTrue(anon["checklist"]["ws_auth_configured"])
        self.assertFalse(anon["checklist"]["carrier_provisioned"])
        self.assertFalse(anon["external_actions_enabled"])
        authed = asyncio.run(daemon.activation_status(
            authorization="Bearer daemon-secret"))
        # Daemon authenticated, no carrier: CLOUD_CONNECTED, never PRODUCTION.
        self.assertEqual(authed["mode"], "CLOUD_CONNECTED")
        self.assertFalse(authed["connection_verified"])
        self.engine.carrier_adapter = FakeAdapter(FULL_CARRIER)
        prod = asyncio.run(daemon.activation_status(
            authorization="Bearer daemon-secret"))
        self.assertEqual(prod["mode"], "PRODUCTION")
        self.assertTrue(prod["connection_verified"])
        self.assertTrue(prod["checklist"]["sip_registered"])
        self.assertTrue(prod["checklist"]["media_verified"])

    def test_node_heartbeat_route_rejects_active_without_carrier(self):
        os.environ["ZENITH01_NODE_TOKEN"] = "z-token"
        for state in ("CONNECTING", "IDLE", "DIALING", "RINGING"):
            resp = asyncio.run(daemon.node_heartbeat(
                "ZENITH-01", NodeHeartbeat(state=state),
                x_node_token="z-token"))
            self.assertTrue(resp["accepted"], state)
        resp = asyncio.run(daemon.node_heartbeat(
            "ZENITH-01", NodeHeartbeat(state="ACTIVE"), x_node_token="z-token"))
        self.assertEqual(resp.status_code, 409)
        body = json.loads(resp.body)
        self.assertEqual(body["reason"], "ACTIVE_WITHOUT_CARRIER_SESSION")
        # Nothing was recorded as ACTIVE.
        states = [r["state"] for r in self.engine.ledger.fetch_recent(10)]
        self.assertNotIn("ACTIVE", states)

    def test_node_heartbeat_route_unauthorized(self):
        resp = asyncio.run(daemon.node_heartbeat(
            "ZENITH-01", NodeHeartbeat(state="CONNECTING"),
            x_node_token="wrong"))
        self.assertEqual(resp.status_code, 401)

    def test_ws_ticket_single_use_and_expiry(self):
        os.environ["DAEMON_ACCESS_TOKEN"] = "daemon-secret"
        denied = asyncio.run(daemon.ws_ticket(authorization="Bearer wrong"))
        self.assertEqual(denied.status_code, 401)
        issued = asyncio.run(daemon.ws_ticket(
            authorization="Bearer daemon-secret"))
        ticket = issued["ticket"]
        self.assertTrue(self.engine.consume_ws_ticket(ticket))
        self.assertFalse(self.engine.consume_ws_ticket(ticket))  # single use
        expired = self.engine.issue_ws_ticket(ttl_sec=-1)
        self.assertFalse(self.engine.consume_ws_ticket(expired))
        self.assertFalse(self.engine.consume_ws_ticket("not-a-ticket"))
        self.assertFalse(self.engine.consume_ws_ticket(None))

    def test_health_reports_activation_honestly(self):
        health = asyncio.run(daemon.health())
        self.assertEqual(health["activation_mode"], "SIMULATION")
        self.assertFalse(health["carrier_status"]["registered"])
        self.assertFalse(health["external_actions_enabled"])


class LedgerLegacyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.tmp.name, "ledger.db")

    def tearDown(self):
        self.tmp.cleanup()

    def _make_legacy_db(self):
        """Pre-SSE-001 schema: NOT NULL telemetry, no new columns."""
        conn = sqlite3.connect(self.db)
        conn.execute("""
            CREATE TABLE call_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id TEXT UNIQUE NOT NULL, node_id TEXT NOT NULL,
                rotation TEXT NOT NULL, session_id TEXT NOT NULL,
                event TEXT NOT NULL, state TEXT NOT NULL,
                timestamp_utc TEXT NOT NULL, monotonic_sec REAL NOT NULL,
                source TEXT NOT NULL, duration_seconds REAL NOT NULL,
                latency_ms REAL NOT NULL, jitter_ms REAL NOT NULL,
                packet_loss_pct REAL NOT NULL,
                connection_verified INTEGER NOT NULL,
                external_actions_enabled INTEGER NOT NULL,
                sha256_chain TEXT NOT NULL)""")
        rec = {
            "event_id": "CALL-000001", "node_id": "ZENITH-01",
            "rotation": "CW_ORIGIN", "session_id": "SESSION-LEGACY",
            "event": "CALL_IDLE", "state": "IDLE",
            "timestamp_utc": "2026-12-17T10:00:00.000Z",
            "monotonic_sec": 100.0, "source": "SIMULATION_ENGINE",
            "duration_seconds": 0.0, "latency_ms": 11.4, "jitter_ms": 1.6,
            "packet_loss_pct": 0.0, "connection_verified": False,
            "external_actions_enabled": False,
        }
        rec["sha256_chain"] = hashlib.sha256(
            (json.dumps(rec, sort_keys=True) + "0" * 64).encode()).hexdigest()
        conn.execute(
            "INSERT INTO call_events (event_id, node_id, rotation, "
            "session_id, event, state, timestamp_utc, monotonic_sec, "
            "source, duration_seconds, latency_ms, jitter_ms, "
            "packet_loss_pct, connection_verified, "
            "external_actions_enabled, sha256_chain) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (rec["event_id"], rec["node_id"], rec["rotation"],
             rec["session_id"], rec["event"], rec["state"],
             rec["timestamp_utc"], rec["monotonic_sec"], rec["source"],
             rec["duration_seconds"], rec["latency_ms"], rec["jitter_ms"],
             rec["packet_loss_pct"], 0, 0, rec["sha256_chain"]))
        conn.commit()
        conn.close()
        return rec

    def test_legacy_row_migrates_and_verifies_with_new_row(self):
        legacy = self._make_legacy_db()
        ledger = PersistentLedger(db_path=self.db)
        try:
            self.assertTrue(ledger.verify_integrity()["valid"])
            stored = ledger.fetch_recent(limit=1)[0]
            self.assertIsNone(stored["simulation"])  # legacy NULLs preserved
            # Append an SSE-001 row with null telemetry after the legacy row.
            engine = SignalServerEngine(
                log_path=os.path.join(self.tmp.name, "ledger.jsonl"),
                db_path=self.db)
            rec = engine.emit_event(
                "ANDROID-EDGE-01", "DEVICE_OBSERVER", "IDLE",
                "ANDROID_TELECOM_OBSERVER", None, False, simulation=False)
            self.assertEqual(rec["previous_hash"], legacy["sha256_chain"])
            self.assertIsNone(rec["jitter_ms"])
            result = engine.ledger.verify_integrity()
            self.assertTrue(result["valid"], result)
            self.assertEqual(result["verified_records"], 2)
        finally:
            ledger.close()


class FrontendGuardTests(unittest.TestCase):
    def _read(self, *parts):
        with open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
            return fh.read()

    def test_index_negative_test_guard_strings(self):
        html = self._read("docs", "index.html")
        for token in ("UNVERIFIED CLAIM REJECTED", "CLOUD_CONNECTED",
                      "PRODUCTION", "activation_status", "UNAVAILABLE",
                      "Browser Sim Mode (Test Only)", "Pause Display",
                      "daemon-token", "/api/ws-ticket", "activation.html",
                      "EXAMPLE ONLY"):
            self.assertIn(token, html, token)
        # Token is memory-only: no web storage usage in the page script.
        self.assertNotIn("localStorage.setItem", html)
        self.assertNotIn("sessionStorage", html)

    def test_activation_page_honest_status(self):
        html = self._read("docs", "activation.html")
        for token in ("SSE-001", "PHASE C PENDING", "NOT_CONTACTED",
                      "Enabling service contact points",
                      "UNVERIFIED CLAIM REJECTED", "index.html",
                      "external_actions_enabled=false"):
            self.assertIn(token, html, token)


class ServiceContactPointsTests(unittest.TestCase):
    def test_registry_loads_and_validates(self):
        registry = load_registry()
        self.assertEqual(validate_registry(registry), [])
        self.assertFalse(registry["external_actions_enabled"])
        summary = summary_counts(registry)
        self.assertEqual(summary["total"], len(registry["entries"]))
        self.assertGreaterEqual(summary["by_category"]["carrier_sip_trunk"], 3)

    def test_every_entry_uncontacted_or_existing(self):
        registry = load_registry()
        for entry in registry["entries"]:
            self.assertIn(entry["status"], (
                "NOT_CONTACTED", "NOT_PROVISIONED",
                "EXISTING_ACCOUNT_PAYMENT_PENDING"), entry["id"])
            self.assertFalse(entry["external_actions_enabled"], entry["id"])

    def test_no_credential_like_strings(self):
        registry = load_registry()
        blob = json.dumps(registry)
        self.assertNotIn("REPLACE_ME", blob)
        # Validator itself rejects credential-like values.
        bad = json.loads(blob)
        bad["entries"][0]["notes"] = "pass" + "word" + "=hunter2"
        self.assertTrue(validate_registry(bad))

    def test_claimed_status_without_evidence_rejected(self):
        registry = load_registry()
        claimed = json.loads(json.dumps(registry))
        claimed["entries"][0]["status"] = "PROVISIONED"
        errors = validate_registry(claimed)
        self.assertTrue(any("evidence" in e for e in errors), errors)

    def test_cheapest_path_estimate_arithmetic(self):
        estimate = cheapest_path_estimate(load_registry())
        c = estimate["components_usd"]
        self.assertAlmostEqual(
            estimate["estimated_first_month_low_usd"],
            c["carrier_fixed_first_month_low"] + c["test_minutes_allowance"]
            + c["daemon_host_monthly_low"] + c["asterisk_self_hosted"])
        self.assertAlmostEqual(
            estimate["estimated_first_month_high_usd"],
            c["carrier_fixed_first_month_high"] + c["test_minutes_allowance"]
            + c["daemon_host_monthly_high"] + c["asterisk_self_hosted"])
        self.assertLess(estimate["estimated_first_month_low_usd"],
                        estimate["estimated_first_month_high_usd"])
        self.assertIn("ESTIMATE", estimate["label"])

    def test_endpoint_returns_registry(self):
        resp = asyncio.run(daemon.service_contact_points())
        self.assertEqual(resp["summary"]["total"],
                         len(resp["registry"]["entries"]))
        self.assertFalse(resp["external_actions_enabled"])
        self.assertIn("estimated_first_month_low_usd",
                      resp["cheapest_path_estimate"])


if __name__ == "__main__":
    unittest.main()
