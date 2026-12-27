"""The token bucket empties under a flood and refills over time."""

from __future__ import annotations

from network.db import Database
from network.ratelimit import SQLiteRateLimiter


def test_bucket_empties_then_refills(tmp_path, monkeypatch) -> None:
    import network.ratelimit as rl

    clock = [1000.0]
    monkeypatch.setattr(rl, "now", lambda: clock[0])
    limiter = SQLiteRateLimiter(Database(tmp_path / "r.db"))
    assert [limiter.allow("k", 3, 1.0) for _ in range(4)] == [True, True, True, False]
    clock[0] += 2.0
    assert [limiter.allow("k", 3, 1.0) for _ in range(3)] == [True, True, False]
    assert limiter.allow("other", 3, 1.0)  # buckets are per key
