"""SQLite storage (WAL mode). One small class, one lock, plain SQL you can read."""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS owners (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    public_key TEXT NOT NULL UNIQUE,
    is_trust_anchor INTEGER NOT NULL DEFAULT 0,
    suspended INTEGER NOT NULL DEFAULT 0,
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS agents (
    id TEXT PRIMARY KEY,                 -- sha256(public_key)[:16]
    display_name TEXT NOT NULL,
    owner_id TEXT NOT NULL REFERENCES owners(id),
    public_key TEXT NOT NULL UNIQUE,
    capabilities TEXT NOT NULL,          -- JSON list
    permissions TEXT NOT NULL,           -- JSON list
    status TEXT NOT NULL DEFAULT 'probation',  -- probation | active | suspended | quarantined
    owner_signature TEXT NOT NULL,
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY,
    parent_id TEXT REFERENCES tasks(id),
    requester_id TEXT NOT NULL REFERENCES agents(id),
    capability TEXT NOT NULL,
    input TEXT NOT NULL,                 -- JSON
    status TEXT NOT NULL,                -- offered | open | claimed | submitted | verified | failed
    offered_to TEXT,
    assignee_id TEXT,
    stake REAL NOT NULL DEFAULT 0,
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS submissions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id TEXT NOT NULL REFERENCES tasks(id),
    agent_id TEXT NOT NULL,
    output TEXT NOT NULL,                -- JSON
    check_ok INTEGER NOT NULL,
    check_detail TEXT NOT NULL,
    signature TEXT NOT NULL,
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id TEXT NOT NULL,
    reviewer_id TEXT NOT NULL,
    target_id TEXT NOT NULL,
    verdict TEXT NOT NULL,
    reason TEXT NOT NULL,
    signature TEXT NOT NULL,
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS rep_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    agent_id TEXT NOT NULL,
    delta REAL NOT NULL,
    outcome REAL NOT NULL,
    weight REAL NOT NULL,
    novelty REAL NOT NULL,
    reason_code TEXT NOT NULL,
    source_id TEXT,
    audit_seq INTEGER,
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_log (
    seq INTEGER PRIMARY KEY,
    ts REAL NOT NULL,
    actor_id TEXT NOT NULL,
    actor_name TEXT NOT NULL,
    action TEXT NOT NULL,
    reason TEXT NOT NULL,
    result TEXT NOT NULL,
    status_code INTEGER NOT NULL,
    payload_hash TEXT NOT NULL,
    signature TEXT NOT NULL,
    prev_hash TEXT NOT NULL,
    hash TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS nonces (
    agent_id TEXT NOT NULL,
    nonce TEXT NOT NULL,
    ts REAL NOT NULL,
    PRIMARY KEY (agent_id, nonce)
);
CREATE TABLE IF NOT EXISTS control (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS rate_buckets (
    key TEXT PRIMARY KEY,
    tokens REAL NOT NULL,
    updated REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS attack_results (
    name TEXT PRIMARY KEY,
    data TEXT NOT NULL,                  -- JSON, shape used by the dashboard
    created_at REAL NOT NULL
);
"""


class Database:
    """A single SQLite connection shared by the server's threads, guarded by one lock."""

    def __init__(self, path: Path | str):
        self.path = str(path)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(self.path, check_same_thread=False, isolation_level=None)
        self._conn.row_factory = sqlite3.Row
        if self.path != ":memory:":
            self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA foreign_keys=ON")
        self._conn.executescript(SCHEMA)

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """All-or-nothing block: either every write inside it lands, or none does."""
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                yield self._conn
                self._conn.execute("COMMIT")
            except BaseException:
                self._conn.execute("ROLLBACK")
                raise

    def execute(self, sql: str, params: tuple[Any, ...] = ()) -> sqlite3.Cursor:
        with self._lock:
            return self._conn.execute(sql, params)

    def one(self, sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute(sql, params).fetchone()
        return dict(row) if row else None

    def all(self, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(r) for r in self._conn.execute(sql, params).fetchall()]

    def reset(self) -> None:
        """Wipe every table. Used by the demo so each run starts clean."""
        with self._lock:
            tables = [r["name"] for r in self.all("SELECT name FROM sqlite_master WHERE type='table'")]
            self._conn.execute("PRAGMA foreign_keys=OFF")
            try:
                for name in tables:
                    self._conn.execute(f"DELETE FROM {name}")  # noqa: S608 - names come from SQLite
            finally:
                self._conn.execute("PRAGMA foreign_keys=ON")

    def close(self) -> None:
        with self._lock:
            self._conn.close()


def now() -> float:
    return time.time()


def to_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True)


def from_json(value: str) -> Any:
    return json.loads(value)
