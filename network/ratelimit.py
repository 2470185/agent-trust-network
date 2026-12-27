"""Token-bucket rate limiter.

Analogy: a jar of tokens that refills slowly. Each request takes one token; an empty jar
means "wait". The interface is tiny so a Redis version could replace it without callers
changing (see "left out and why" in WRITEUP.md).
"""

from __future__ import annotations

from typing import Protocol

from network.db import Database, now


class RateLimiter(Protocol):
    def allow(self, key: str, capacity: float, refill_per_second: float) -> bool: ...


class SQLiteRateLimiter:
    def __init__(self, db: Database):
        self.db = db

    def allow(self, key: str, capacity: float, refill_per_second: float) -> bool:
        with self.db.transaction() as conn:
            row = conn.execute("SELECT tokens, updated FROM rate_buckets WHERE key = ?", (key,)).fetchone()
            t = now()
            tokens = capacity if row is None else min(
                capacity, row["tokens"] + (t - row["updated"]) * refill_per_second
            )
            allowed = tokens >= 1.0
            if allowed:
                tokens -= 1.0
            conn.execute(
                "INSERT INTO rate_buckets (key, tokens, updated) VALUES (?,?,?) "
                "ON CONFLICT(key) DO UPDATE SET tokens = excluded.tokens, updated = excluded.updated",
                (key, tokens, t),
            )
            return allowed
