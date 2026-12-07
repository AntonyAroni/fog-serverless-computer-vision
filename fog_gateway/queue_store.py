import json
import sqlite3
import threading
from dataclasses import dataclass
from datetime import UTC, datetime

from config import SQLITE_DB_PATH


@dataclass
class QueuedEvent:
    row_id: int
    payload: dict
    thumbnail: bytes | None
    attempts: int


def utc_now_iso() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


class SqliteEventQueue:
    """Persistent SQLite queue with a separate discarded-events table."""

    def __init__(self, db_path: str = SQLITE_DB_PATH):
        self.db_path = db_path
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        # WAL: si el fog se cae a mitad de una escritura, la cola no se corrompe.
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._init_tables()

    def _init_tables(self) -> None:
        with self._lock:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS cola (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    payload TEXT NOT NULL,
                    thumbnail BLOB,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    next_retry_ts REAL NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                )
                """
            )
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS descartados (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    payload TEXT NOT NULL,
                    status_code INTEGER,
                    error TEXT,
                    discarded_at TEXT NOT NULL
                )
                """
            )
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def enqueue(self, payload: dict, thumbnail: bytes | None = None) -> int:
        raw = json.dumps(payload)
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO cola (payload, thumbnail, attempts, next_retry_ts, created_at) VALUES (?, ?, 0, 0, ?)",
                (raw, thumbnail, utc_now_iso()),
            )
            self._conn.commit()
            return int(cur.lastrowid)

    def replace_heartbeat(self, payload: dict) -> int:
        """Encola un latido del nodo y borra el que siguiera pendiente."""
        raw = json.dumps(payload)
        with self._lock:
            self._conn.execute(
                "DELETE FROM cola WHERE json_extract(payload, '$.event_type') = 'node_heartbeat'"
            )
            cur = self._conn.execute(
                "INSERT INTO cola (payload, thumbnail, attempts, next_retry_ts, created_at) VALUES (?, NULL, 0, 0, ?)",
                (raw, utc_now_iso()),
            )
            self._conn.commit()
            return int(cur.lastrowid)

    def peek_ready(self, now_ts: float) -> QueuedEvent | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT id, payload, thumbnail, attempts FROM cola WHERE next_retry_ts <= ? ORDER BY id ASC LIMIT 1",
                (now_ts,),
            ).fetchone()
            if row is None:
                return None
            return QueuedEvent(
                row_id=row[0],
                payload=json.loads(row[1]),
                thumbnail=row[2],
                attempts=row[3],
            )

    def mark_sent(self, row_id: int) -> None:
        with self._lock:
            self._conn.execute("DELETE FROM cola WHERE id = ?", (row_id,))
            self._conn.commit()

    def reschedule(self, row_id: int, attempts: int, next_retry_ts: float) -> None:
        with self._lock:
            self._conn.execute(
                "UPDATE cola SET attempts = ?, next_retry_ts = ? WHERE id = ?",
                (attempts, next_retry_ts, row_id),
            )
            self._conn.commit()

    def reset_pending_retries(self) -> None:
        """Al volver la conexion, permite drenar de inmediato los demas eventos en cola."""
        with self._lock:
            self._conn.execute("UPDATE cola SET next_retry_ts = 0 WHERE next_retry_ts > 0")
            self._conn.commit()

    def discard(self, row_id: int, payload: dict, status_code: int, error: str) -> None:
        raw = json.dumps(payload)
        with self._lock:
            self._conn.execute(
                "INSERT INTO descartados (payload, status_code, error, discarded_at) VALUES (?, ?, ?, ?)",
                (raw, status_code, error, utc_now_iso()),
            )
            self._conn.execute("DELETE FROM cola WHERE id = ?", (row_id,))
            self._conn.commit()

    def pending_count(self) -> int:
        with self._lock:
            row = self._conn.execute("SELECT COUNT(*) FROM cola").fetchone()
            return int(row[0]) if row else 0

    def discarded_count(self) -> int:
        with self._lock:
            row = self._conn.execute("SELECT COUNT(*) FROM descartados").fetchone()
            return int(row[0]) if row else 0
