"""Persistent, hash-chained event ledger for signal-server-engine.

By Erik Ivan Rivera, DBA D3M13N 𖤐 CAPSULECRAFT.

Backends:
- SQLite (default): path from ``LEDGER_DB_PATH`` or
  ``logs/capsulecraft_ledger.db``. Survives daemon restarts only where the
  filesystem itself persists (local disk or a mounted volume); on an
  ephemeral container filesystem it resets with the container.
- MariaDB/MySQL (optional): when ``DATABASE_URL=mysql://user:pass@host:3306/db``
  is set, via PyMySQL. Credentials come from the environment only, never
  from this repository. NOTE: this backend is implemented against the
  PyMySQL DB-API but is UNTESTED against a live MariaDB server. The daemon
  must be able to reach the database over the network — shared-hosting
  MariaDB (e.g. IONOS) typically blocks external DB connections, so a
  cloud daemon cannot use it directly.

The stored columns are exactly the hashed record fields (including
``external_actions_enabled``) plus ``sha256_chain``, so ``verify_integrity``
can reconstruct the exact payload the daemon hashed.

SSE-001: records also carry ``simulation``, ``carrier_registered``,
``session_established``, ``media_verified``, ``previous_hash`` and
``telemetry_source``. Those fields ARE part of the hashed payload for new
records. ``sha256_chain``, its alias ``event_hash``, ``signature`` and
``signature_status`` are stored but excluded from the hash (the signature
is computed over the finished record, hash included). Legacy rows written
before SSE-001 have NULL in every new column and verify against the legacy
payload (``RECORD_FIELDS`` only). Telemetry columns (latency/jitter/packet
loss) are nullable: unavailable measurements are NULL, never 0.
"""
import hashlib
import json
import os
import sqlite3
import threading
from urllib.parse import unquote, urlparse

# Every field the daemon hashes, in record order. sha256_chain is the hash
# of json.dumps(payload, sort_keys=True) + previous_hash.
RECORD_FIELDS = [
    "event_id",
    "node_id",
    "rotation",
    "session_id",
    "event",
    "state",
    "timestamp_utc",
    "monotonic_sec",
    "source",
    "duration_seconds",
    "latency_ms",
    "jitter_ms",
    "packet_loss_pct",
    "connection_verified",
    "external_actions_enabled",
]

# SSE-001 fields added to the hashed payload for new records.
NEW_RECORD_FIELDS = [
    "simulation",
    "carrier_registered",
    "session_established",
    "media_verified",
    "previous_hash",
    "telemetry_source",
]

# Full hashed payload for new (SSE-001) records.
ALL_RECORD_FIELDS = RECORD_FIELDS + NEW_RECORD_FIELDS

# Stored but never hashed: the hash itself, its alias, and the signature.
UNHASHED_FIELDS = ["sha256_chain", "event_hash", "signature", "signature_status"]

_BOOL_FIELDS = ("connection_verified", "external_actions_enabled")
_NULLABLE_BOOL_FIELDS = (
    "simulation", "carrier_registered", "session_established", "media_verified",
)
_FLOAT_FIELDS = (
    "monotonic_sec",
    "duration_seconds",
    "latency_ms",
    "jitter_ms",
    "packet_loss_pct",
)

_SQLITE_DDL = """
CREATE TABLE IF NOT EXISTS call_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT UNIQUE NOT NULL,
    node_id TEXT NOT NULL,
    rotation TEXT NOT NULL,
    session_id TEXT NOT NULL,
    event TEXT NOT NULL,
    state TEXT NOT NULL,
    timestamp_utc TEXT NOT NULL,
    monotonic_sec REAL NOT NULL,
    source TEXT NOT NULL,
    duration_seconds REAL NOT NULL,
    latency_ms REAL,
    jitter_ms REAL,
    packet_loss_pct REAL,
    connection_verified INTEGER NOT NULL,
    external_actions_enabled INTEGER NOT NULL,
    simulation INTEGER,
    carrier_registered INTEGER,
    session_established INTEGER,
    media_verified INTEGER,
    previous_hash TEXT,
    telemetry_source TEXT,
    sha256_chain TEXT NOT NULL,
    event_hash TEXT,
    signature TEXT,
    signature_status TEXT
)
"""

# MySQL/MariaDB DDL. UNTESTED against a live server (see module docstring).
_MYSQL_DDL = """
CREATE TABLE IF NOT EXISTS call_events (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    event_id VARCHAR(32) UNIQUE NOT NULL,
    node_id VARCHAR(64) NOT NULL,
    rotation VARCHAR(64) NOT NULL,
    session_id VARCHAR(64) NOT NULL,
    event VARCHAR(64) NOT NULL,
    state VARCHAR(32) NOT NULL,
    timestamp_utc VARCHAR(40) NOT NULL,
    monotonic_sec DOUBLE NOT NULL,
    source VARCHAR(96) NOT NULL,
    duration_seconds DOUBLE NOT NULL,
    latency_ms DOUBLE NULL,
    jitter_ms DOUBLE NULL,
    packet_loss_pct DOUBLE NULL,
    connection_verified TINYINT(1) NOT NULL,
    external_actions_enabled TINYINT(1) NOT NULL,
    simulation TINYINT(1) NULL,
    carrier_registered TINYINT(1) NULL,
    session_established TINYINT(1) NULL,
    media_verified TINYINT(1) NULL,
    previous_hash CHAR(64) NULL,
    telemetry_source VARCHAR(64) NULL,
    sha256_chain CHAR(64) NOT NULL,
    event_hash CHAR(64) NULL,
    signature CHAR(64) NULL,
    signature_status VARCHAR(64) NULL
) ENGINE=InnoDB
"""

_COLUMNS = ", ".join(ALL_RECORD_FIELDS + UNHASHED_FIELDS)


def _counter_from_event_id(event_id):
    """Event counter parsed from the event_id (CALL-000042 -> 42), not row id."""
    try:
        return int(str(event_id).rsplit("-", 1)[-1])
    except (ValueError, IndexError):
        return 0


class PersistentLedger:
    """Append-only hash-chained ledger on SQLite (default) or MariaDB."""

    def __init__(self, db_path=None, database_url=None):
        self._lock = threading.Lock()
        url = database_url if database_url is not None else os.environ.get("DATABASE_URL", "")
        if url.startswith(("mysql://", "mariadb://")):
            self.backend = "mariadb"
            self._ph = "%s"
            self._conn = self._connect_mysql(url)
            self._execute(_MYSQL_DDL)
            self._migrate_mysql_columns()
        else:
            self.backend = "sqlite"
            self._ph = "?"
            path = db_path or os.environ.get(
                "LEDGER_DB_PATH", "logs/capsulecraft_ledger.db"
            )
            self.db_path = path
            parent = os.path.dirname(path)
            if parent:
                os.makedirs(parent, exist_ok=True)
            self._conn = sqlite3.connect(path, check_same_thread=False)
            self._conn.row_factory = sqlite3.Row
            if path != ":memory:":
                self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.execute("PRAGMA synchronous=NORMAL")
            self._execute(_SQLITE_DDL)
            self._migrate_sqlite_columns()


    # -- SSE-001 schema migration ------------------------------------------
    _NEW_COLUMN_TYPES_SQLITE = {
        "simulation": "INTEGER", "carrier_registered": "INTEGER",
        "session_established": "INTEGER", "media_verified": "INTEGER",
        "previous_hash": "TEXT", "telemetry_source": "TEXT",
        "event_hash": "TEXT", "signature": "TEXT",
        "signature_status": "TEXT",
    }
    _NEW_COLUMN_TYPES_MYSQL = {
        "simulation": "TINYINT(1) NULL",
        "carrier_registered": "TINYINT(1) NULL",
        "session_established": "TINYINT(1) NULL",
        "media_verified": "TINYINT(1) NULL",
        "previous_hash": "CHAR(64) NULL",
        "telemetry_source": "VARCHAR(64) NULL",
        "event_hash": "CHAR(64) NULL", "signature": "CHAR(64) NULL",
        "signature_status": "VARCHAR(64) NULL",
    }
    _NULLABLE_TELEMETRY = ("latency_ms", "jitter_ms", "packet_loss_pct")

    def _migrate_sqlite_columns(self):
        """Add SSE-001 columns to a pre-existing DB; relax telemetry
        NOT NULL (unavailable measurements must store as NULL) via a
        table rebuild that preserves every existing row and hash."""
        info = self._rows("PRAGMA table_info(call_events)")
        columns = {row["name"]: row for row in info}
        needs_rebuild = any(
            columns.get(name, {}).get("notnull") for name in self._NULLABLE_TELEMETRY
        )
        if needs_rebuild:
            common = [c for c in (["id"] + ALL_RECORD_FIELDS + UNHASHED_FIELDS)
                      if c in columns]
            cols = ", ".join(common)
            self._execute("ALTER TABLE call_events RENAME TO call_events_legacy")
            self._execute(_SQLITE_DDL)
            self._execute(
                f"INSERT INTO call_events ({cols}) "
                f"SELECT {cols} FROM call_events_legacy"
            )
            self._execute("DROP TABLE call_events_legacy")
            self._conn.commit()
            info = self._rows("PRAGMA table_info(call_events)")
            columns = {row["name"]: row for row in info}
        for name, decl in self._NEW_COLUMN_TYPES_SQLITE.items():
            if name not in columns:
                self._execute(
                    f"ALTER TABLE call_events ADD COLUMN {name} {decl}")
        self._conn.commit()

    def _migrate_mysql_columns(self):
        """MariaDB/MySQL equivalent. UNTESTED against a live server."""
        rows = self._rows(
            "SELECT COLUMN_NAME AS name, IS_NULLABLE AS nullable "
            "FROM information_schema.COLUMNS "
            "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'call_events'"
        )
        columns = {row["name"]: row for row in rows}
        for name, decl in self._NEW_COLUMN_TYPES_MYSQL.items():
            if name not in columns:
                self._execute(
                    f"ALTER TABLE call_events ADD COLUMN {name} {decl}")
        for name in self._NULLABLE_TELEMETRY:
            if columns.get(name, {}).get("nullable") == "NO":
                self._execute(
                    f"ALTER TABLE call_events MODIFY {name} DOUBLE NULL")

    @staticmethod
    def _connect_mysql(url):
        import pymysql  # optional dependency, only needed for MariaDB
        from pymysql.cursors import DictCursor

        parts = urlparse(url)
        return pymysql.connect(
            host=parts.hostname or "127.0.0.1",
            port=parts.port or 3306,
            user=unquote(parts.username or ""),
            password=unquote(parts.password or ""),
            database=parts.path.lstrip("/"),
            charset="utf8mb4",
            autocommit=True,
            cursorclass=DictCursor,
        )

    # -- low-level helpers -------------------------------------------------
    def _execute(self, sql, params=()):
        cur = self._conn.cursor()
        cur.execute(sql, params)
        return cur

    def _rows(self, sql, params=()):
        cur = self._execute(sql, params)
        rows = cur.fetchall()
        cur.close()
        return [dict(r) for r in rows]

    @staticmethod
    def _to_record(row):
        rec = {}
        for field in ALL_RECORD_FIELDS:
            value = row.get(field)
            if field in _BOOL_FIELDS:
                value = bool(value)
            elif field in _NULLABLE_BOOL_FIELDS:
                value = None if value is None else bool(value)
            elif field in _FLOAT_FIELDS:
                # Unavailable telemetry stays None; never coerced to 0.
                value = None if value is None else float(value)
            rec[field] = value
        for field in UNHASHED_FIELDS:
            rec[field] = row.get(field)
        return rec

    # -- public API --------------------------------------------------------
    def count(self):
        with self._lock:
            rows = self._rows("SELECT COUNT(*) AS n FROM call_events")
            return int(rows[0]["n"])

    def append(self, record):
        values = []
        for field in ALL_RECORD_FIELDS:
            value = record.get(field, False if field in _BOOL_FIELDS else None)
            if field in _BOOL_FIELDS:
                value = 1 if value else 0
            elif field in _NULLABLE_BOOL_FIELDS and value is not None:
                value = 1 if value else 0
            values.append(value)
        for field in UNHASHED_FIELDS:
            # event_hash is the alias of sha256_chain when not set apart.
            values.append(record.get(field, record.get("sha256_chain")
                                     if field == "event_hash" else None))
        placeholders = ", ".join([self._ph] * len(values))
        with self._lock:
            cur = self._execute(
                f"INSERT INTO call_events ({_COLUMNS}) VALUES ({placeholders})",
                tuple(values),
            )
            cur.close()
            if self.backend == "sqlite":
                self._conn.commit()

    def fetch_recent(self, limit=25):
        with self._lock:
            rows = self._rows(
                f"SELECT {_COLUMNS} FROM call_events ORDER BY id DESC LIMIT {self._ph}",
                (int(limit),),
            )
        return [self._to_record(r) for r in rows]

    def get_last_state(self):
        """Return (tip_hash, event_counter) to resume the chain after restart.

        The counter is parsed from the last event_id, never from the row id,
        so migrated or externally seeded ledgers resume at the right number.
        """
        with self._lock:
            rows = self._rows(
                "SELECT event_id, sha256_chain FROM call_events "
                "ORDER BY id DESC LIMIT 1"
            )
        if not rows:
            return "0" * 64, 0
        return rows[0]["sha256_chain"], _counter_from_event_id(rows[0]["event_id"])

    def verify_integrity(self):
        """Recompute the whole chain from the exact hashed payloads."""
        with self._lock:
            rows = self._rows(
                f"SELECT {_COLUMNS} FROM call_events ORDER BY id ASC"
            )
        prev_hash = "0" * 64
        for idx, row in enumerate(rows, start=1):
            rec = self._to_record(row)
            # Legacy rows (pre-SSE-001) have NULL in every new column and
            # hashed only RECORD_FIELDS; new rows hash ALL_RECORD_FIELDS.
            is_legacy = all(rec[field] is None for field in NEW_RECORD_FIELDS)
            payload_fields = RECORD_FIELDS if is_legacy else ALL_RECORD_FIELDS
            payload = {field: rec[field] for field in payload_fields}
            expected = hashlib.sha256(
                (json.dumps(payload, sort_keys=True) + prev_hash).encode("utf-8")
            ).hexdigest()
            chain_link_ok = (
                is_legacy or rec["previous_hash"] == prev_hash
            ) and (
                rec["event_hash"] is None
                or rec["event_hash"] == rec["sha256_chain"]
            )
            if expected != rec["sha256_chain"] or not chain_link_ok:
                return {
                    "valid": False,
                    "verified_records": idx - 1,
                    "broken_at_row": idx,
                    "broken_at_event_id": rec["event_id"],
                    "expected_hash": expected,
                    "stored_hash": rec["sha256_chain"],
                    "tip_hash": prev_hash,
                    "storage_backend": self.backend,
                }
            prev_hash = expected
        return {
            "valid": True,
            "verified_records": len(rows),
            "tip_hash": prev_hash,
            "storage_backend": self.backend,
        }

    def migrate_jsonl(self, jsonl_path):
        """Import an existing JSONL ledger once, preserving the chain.

        Only runs when the database is empty. Returns records imported.
        """
        if self.count() > 0 or not jsonl_path or not os.path.exists(jsonl_path):
            return 0
        imported = 0
        with open(jsonl_path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if not isinstance(rec, dict) or "sha256_chain" not in rec:
                    continue
                rec.setdefault("external_actions_enabled", False)
                rec.setdefault("connection_verified", False)
                self.append(rec)
                imported += 1
        return imported

    def close(self):
        with self._lock:
            self._conn.close()
