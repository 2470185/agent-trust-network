"""The hash-chained audit log notices any edit or deletion."""

from __future__ import annotations

from agents.world import run_job
from network.audit import verify_chain


def test_chain_is_intact_after_a_job(world, db) -> None:
    run_job(world)
    assert verify_chain(db) == {"ok": True, "first_broken_seq": None}


def test_editing_a_row_breaks_the_chain_at_that_row(world, db) -> None:
    run_job(world)
    db.execute("UPDATE audit_log SET reason = 'nothing to see here' WHERE seq = 5")
    assert verify_chain(db) == {"ok": False, "first_broken_seq": 5}


def test_deleting_a_row_breaks_the_chain(world, db) -> None:
    run_job(world)
    db.execute("DELETE FROM audit_log WHERE seq = 7")
    assert verify_chain(db)["first_broken_seq"] == 7


def test_editing_a_reputation_event_is_detected(world, db) -> None:
    run_job(world)
    event = db.one("SELECT id, audit_seq FROM rep_events ORDER BY id LIMIT 1")
    db.execute("UPDATE rep_events SET delta = 50 WHERE id = ?", (event["id"],))
    assert verify_chain(db) == {"ok": False, "first_broken_seq": event["audit_seq"]}


def test_verify_route(world, http) -> None:
    assert http.get("/api/audit/verify").json()["ok"] is True
