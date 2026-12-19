import hashlib
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp()
os.environ.setdefault("LEDGER_PATH", os.path.join(_tmp, "ledger.jsonl"))
os.environ.setdefault("LEDGER_DB_PATH", os.path.join(_tmp, "ledger.db"))

import api.daemon_server as daemon  # noqa: E402
from api.daemon_server import ObservedEvent, SignalServerEngine  # noqa: E402


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "ledger.jsonl")
        self.db_path = os.path.join(self.tmp.name, "ledger.db")
        self.engine = SignalServerEngine(log_path=self.path, db_path=self.db_path)

    def tearDown(self):
        self.tmp.cleanup()

    def test_simulated_never_verified(self):
        rec = self.engine.emit_event(
            "ZENITH-01", "CW_ORIGIN", "ACTIVE", "SIMULATION_ENGINE", 11.4, True
        )
        self.assertFalse(rec["connection_verified"])
        self.assertFalse(rec["external_actions_enabled"])

    def test_hash_chain_links(self):
        r1 = self.engine.emit_event("ZENITH-01", "CW_ORIGIN", "DIALING")
        r2 = self.engine.emit_event("SOLAR-02", "CCW_RECIPROCAL", "RINGING")
        # SSE-001: hashed payload excludes sha256_chain/event_hash/
        # signature/signature_status; previous_hash is inside the payload.
        unhashed = {"sha256_chain", "event_hash", "signature", "signature_status"}
        payload = {k: v for k, v in r2.items() if k not in unhashed}
        self.assertEqual(r2["previous_hash"], r1["sha256_chain"])
        self.assertEqual(r2["event_hash"], r2["sha256_chain"])
        expected = hashlib.sha256(
            (json.dumps(payload, sort_keys=True) + r1["sha256_chain"]).encode()
        ).hexdigest()
        self.assertEqual(r2["sha256_chain"], expected)

    def test_chain_restores_after_restart(self):
        self.engine.emit_event("ZENITH-01", "CW_ORIGIN", "DIALING")
        last = self.engine.emit_event("ZENITH-01", "CW_ORIGIN", "ACTIVE")
        reopened = SignalServerEngine(log_path=self.path, db_path=self.db_path)
        self.assertEqual(reopened.event_counter, 2)
        self.assertEqual(reopened.prev_hash, last["sha256_chain"])
        nxt = reopened.emit_event("ZENITH-01", "CW_ORIGIN", "IDLE")
        self.assertEqual(nxt["event_id"], "CALL-000003")

    def test_ledger_file_is_jsonl(self):
        self.engine.emit_event("ZENITH-01", "CW_ORIGIN", "IDLE")
        with open(self.path, encoding="utf-8") as f:
            rows = [json.loads(line) for line in f if line.strip()]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["state"], "IDLE")


class ObserveTokenTests(unittest.TestCase):
    """Token behavior without extra deps: call the route coroutine directly."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.engine = SignalServerEngine(
            log_path=os.path.join(self.tmp.name, "ledger.jsonl"),
            db_path=os.path.join(self.tmp.name, "ledger.db"),
        )
        self._saved_engine = daemon.engine
        daemon.engine = self.engine
        self._saved_env = {
            k: os.environ.get(k)
            for k in ("OBSERVE_TOKEN", "CAPSULECRAFT_INGEST_TOKEN")
        }
        for k in self._saved_env:
            os.environ.pop(k, None)

    def tearDown(self):
        daemon.engine = self._saved_engine
        for k, v in self._saved_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        self.tmp.cleanup()

    def _observe(self, **headers):
        import asyncio

        obs = ObservedEvent(state="ACTIVE", connection_verified=True)
        return asyncio.run(daemon.ingest_observed(obs, **headers))

    def test_no_token_configured_records_unverified(self):
        rec = self._observe(x_observe_token="anything")
        self.assertFalse(rec["connection_verified"])
        self.assertEqual(rec["source"], "ANDROID_TELECOM_OBSERVER_UNVERIFIED")

    def test_wrong_token_records_unverified_not_rejected(self):
        os.environ["OBSERVE_TOKEN"] = "server-secret"
        rec = self._observe(x_observe_token="wrong")
        self.assertFalse(rec["connection_verified"])
        self.assertEqual(rec["source"], "ANDROID_TELECOM_OBSERVER_UNVERIFIED")

    def test_correct_token_alone_no_longer_verifies_sse001(self):
        # SSE-001: the observe token authenticates the observer only.
        # Without a carrier adapter confirming registration + session +
        # media, even a correct token (either header, alias env) must
        # NOT record connection_verified=True.
        os.environ["CAPSULECRAFT_INGEST_TOKEN"] = "server-secret"
        rec = self._observe(x_capsulecraft_token="server-secret")
        self.assertFalse(rec["connection_verified"])
        self.assertEqual(rec["source"], "ANDROID_TELECOM_OBSERVER")
        self.assertFalse(rec["carrier_registered"])
        self.assertFalse(rec["simulation"])
        self.assertFalse(rec["external_actions_enabled"])


if __name__ == "__main__":
    unittest.main()
