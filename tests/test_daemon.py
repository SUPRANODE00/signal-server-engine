import hashlib
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("LEDGER_PATH", os.path.join(tempfile.mkdtemp(), "ledger.jsonl"))

from api.daemon_server import SignalServerEngine  # noqa: E402


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "ledger.jsonl")
        self.engine = SignalServerEngine(log_path=self.path)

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
        payload = {k: v for k, v in r2.items() if k != "sha256_chain"}
        expected = hashlib.sha256(
            (json.dumps(payload, sort_keys=True) + r1["sha256_chain"]).encode()
        ).hexdigest()
        self.assertEqual(r2["sha256_chain"], expected)

    def test_chain_restores_after_restart(self):
        self.engine.emit_event("ZENITH-01", "CW_ORIGIN", "DIALING")
        last = self.engine.emit_event("ZENITH-01", "CW_ORIGIN", "ACTIVE")
        reopened = SignalServerEngine(log_path=self.path)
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


if __name__ == "__main__":
    unittest.main()
