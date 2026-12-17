import hashlib
import json
import os
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from api.storage_ledger import PersistentLedger  # noqa: E402


def make_record(counter, prev_hash, state="IDLE", **overrides):
    rec = {
        "event_id": f"CALL-{counter:06d}",
        "node_id": "ZENITH-01",
        "rotation": "CW_ORIGIN",
        "session_id": "SESSION-TEST01",
        "event": f"CALL_{state}",
        "state": state,
        "timestamp_utc": "2026-12-17T10:00:00.000Z",
        "monotonic_sec": 100.0 + counter,
        "source": "SIMULATION_ENGINE",
        "duration_seconds": 0.0,
        "latency_ms": 11.4,
        "jitter_ms": 1.6,
        "packet_loss_pct": 0.0,
        "connection_verified": False,
        "external_actions_enabled": False,
    }
    rec.update(overrides)
    rec["sha256_chain"] = hashlib.sha256(
        (json.dumps(rec, sort_keys=True) + prev_hash).encode()
    ).hexdigest()
    return rec


class StorageLedgerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.tmp.name, "ledger.db")
        self.ledger = PersistentLedger(db_path=self.db)

    def tearDown(self):
        self.ledger.close()
        self.tmp.cleanup()

    def _seed(self, n=3):
        prev = "0" * 64
        recs = []
        for i in range(1, n + 1):
            rec = make_record(i, prev)
            self.ledger.append(rec)
            prev = rec["sha256_chain"]
            recs.append(rec)
        return recs

    def test_append_and_fetch_recent(self):
        recs = self._seed(3)
        recent = self.ledger.fetch_recent(limit=2)
        self.assertEqual([r["event_id"] for r in recent],
                         ["CALL-000003", "CALL-000002"])
        self.assertEqual(recent[0]["sha256_chain"], recs[-1]["sha256_chain"])
        self.assertFalse(recent[0]["connection_verified"])
        self.assertFalse(recent[0]["external_actions_enabled"])

    def test_restart_resume_counter_from_event_id_not_row_id(self):
        # First stored event is CALL-000042 (row id 1): resume must be 42.
        rec = make_record(42, "0" * 64)
        self.ledger.append(rec)
        reopened = PersistentLedger(db_path=self.db)
        try:
            tip, counter = reopened.get_last_state()
            self.assertEqual(counter, 42)
            self.assertEqual(tip, rec["sha256_chain"])
        finally:
            reopened.close()

    def test_verify_chain_valid(self):
        recs = self._seed(4)
        result = self.ledger.verify_integrity()
        self.assertTrue(result["valid"])
        self.assertEqual(result["verified_records"], 4)
        self.assertEqual(result["tip_hash"], recs[-1]["sha256_chain"])
        self.assertEqual(result["storage_backend"], "sqlite")

    def test_verify_chain_empty(self):
        result = self.ledger.verify_integrity()
        self.assertTrue(result["valid"])
        self.assertEqual(result["verified_records"], 0)
        self.assertEqual(result["tip_hash"], "0" * 64)

    def test_tamper_detected(self):
        self._seed(3)
        conn = sqlite3.connect(self.db)
        conn.execute(
            "UPDATE call_events SET state='ACTIVE' WHERE event_id='CALL-000002'"
        )
        conn.commit()
        conn.close()
        result = self.ledger.verify_integrity()
        self.assertFalse(result["valid"])
        self.assertEqual(result["broken_at_event_id"], "CALL-000002")
        self.assertEqual(result["verified_records"], 1)

    def test_jsonl_migration_preserves_chain(self):
        jsonl = os.path.join(self.tmp.name, "activeline_ledger.jsonl")
        prev = "0" * 64
        recs = []
        with open(jsonl, "w", encoding="utf-8") as f:
            for i in range(1, 4):
                rec = make_record(i, prev, state="RINGING")
                f.write(json.dumps(rec) + "\n")
                prev = rec["sha256_chain"]
                recs.append(rec)
        imported = self.ledger.migrate_jsonl(jsonl)
        self.assertEqual(imported, 3)
        self.assertTrue(self.ledger.verify_integrity()["valid"])
        tip, counter = self.ledger.get_last_state()
        self.assertEqual((tip, counter), (recs[-1]["sha256_chain"], 3))
        # Second migration is a no-op once the DB has records.
        self.assertEqual(self.ledger.migrate_jsonl(jsonl), 0)
        self.assertEqual(self.ledger.count(), 3)


if __name__ == "__main__":
    unittest.main()
