"""Reputation: earned only from verified work, weighted by who vouches, never stored as a number.

    score = clamp(START + sum(outcome * weight * novelty), 0, 100)

Analogy: a credit score. Friends saying nice things does not raise it; only repaid loans
count, and one default hurts more than one good payment helps.
"""

from __future__ import annotations

import sqlite3
from typing import Any

import config
from network import audit
from network.db import Database, now

WORK_VERIFIED = "work_verified"
WORK_FAILED = "work_failed"
STAKE_BURNED = "stake_burned"
CHEATING = "caught_cheating"
WRONG_REVIEW = "wrong_review"

STRIKE_CODES = (WORK_FAILED, CHEATING, WRONG_REVIEW)


def _one(db: Database | sqlite3.Connection, sql: str, params: tuple[Any, ...]) -> dict[str, Any]:
    """Works with the shared Database (outside a transaction) or a connection inside one."""
    if isinstance(db, Database):
        return db.one(sql, params) or {}
    row = db.execute(sql, params).fetchone()
    return dict(row) if row else {}


def clamp(value: float) -> float:
    return max(config.MIN_SCORE, min(config.MAX_SCORE, value))


def score(db: Database | sqlite3.Connection, agent_id: str) -> float:
    row = _one(db, "SELECT COALESCE(SUM(delta), 0) AS total FROM rep_events WHERE agent_id = ?",
               (agent_id,))
    return round(clamp(config.START_SCORE + row["total"]), 2)


def locked_stake(db: Database | sqlite3.Connection, agent_id: str) -> float:
    row = _one(db, "SELECT COALESCE(SUM(stake), 0) AS s FROM tasks WHERE assignee_id = ? "
               "AND status IN ('claimed', 'submitted')", (agent_id,))
    return float(row["s"])


def free_reputation(db: Database | sqlite3.Connection, agent_id: str) -> float:
    """Reputation not locked as a deposit on open work (bonus idea: staking)."""
    return round(score(db, agent_id) - locked_stake(db, agent_id), 2)


def requester_weight(conn: sqlite3.Connection, requester: dict[str, Any], worker: dict[str, Any]) -> float:
    """How much a requester's acceptance is worth. A zero-score friend adds zero."""
    if requester["owner_id"] == worker["owner_id"]:
        return 0.0
    owner = conn.execute("SELECT * FROM owners WHERE id = ?", (requester["owner_id"],)).fetchone()
    if owner and owner["is_trust_anchor"]:
        return config.TRUST_ANCHOR_WEIGHT
    if requester["status"] != "active":
        return 0.0
    return min(1.0, score(conn, requester["id"]) / config.REVIEWER_FULL_WEIGHT_AT)


def novelty(conn: sqlite3.Connection, worker_id: str, requester_owner_id: str) -> float:
    """1/sqrt(n) for the n-th reward from the same requester owner: repeats count less."""
    row = conn.execute(
        "SELECT COUNT(*) AS n FROM rep_events e JOIN tasks t ON t.id = e.source_id "
        "JOIN agents r ON r.id = t.requester_id "
        "WHERE e.agent_id = ? AND e.reason_code = ? AND r.owner_id = ?",
        (worker_id, WORK_VERIFIED, requester_owner_id),
    ).fetchone()
    return round(1.0 / ((row["n"] + 1) ** config.NOVELTY_POWER), 4)


def add_event(
    conn: sqlite3.Connection,
    *,
    agent: dict[str, Any],
    outcome: float,
    reason_code: str,
    why: str,
    weight: float = 1.0,
    novelty_value: float = 1.0,
    source_id: str | None = None,
) -> float:
    """Record one reputation change, sealed in the audit log. Returns the delta."""
    event = {
        "agent_id": agent["id"],
        "delta": round(outcome * weight * novelty_value, 4),
        "outcome": outcome,
        "weight": round(weight, 4),
        "novelty": round(novelty_value, 4),
        "reason_code": reason_code,
        "source_id": source_id,
    }
    seq = audit.append(
        conn, actor_id="network", actor_name="network", action="reputation",
        reason=f"{agent['display_name']} {event['delta']:+g} ({reason_code}): {why}",
        payload=audit.rep_event_payload(event),
    )
    conn.execute(
        "INSERT INTO rep_events (agent_id, delta, outcome, weight, novelty, reason_code, source_id,"
        " audit_seq, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
        (event["agent_id"], event["delta"], outcome, event["weight"], event["novelty"],
         reason_code, source_id, seq, now()),
    )
    update_status(conn, agent["id"])
    return event["delta"]


def update_status(conn: sqlite3.Connection, agent_id: str) -> str:
    """probation -> active once trust is earned; anyone -> quarantined after 3 strikes."""
    agent = conn.execute("SELECT * FROM agents WHERE id = ?", (agent_id,)).fetchone()
    status = agent["status"]
    if status in ("suspended", "quarantined"):
        return status
    marks = ",".join("?" * len(STRIKE_CODES))
    strikes = conn.execute(
        f"SELECT COUNT(*) AS n FROM rep_events WHERE agent_id = ? AND reason_code IN ({marks})",  # noqa: S608
        (agent_id, *STRIKE_CODES),
    ).fetchone()["n"]
    verified = conn.execute(
        "SELECT COUNT(*) AS n FROM rep_events WHERE agent_id = ? AND reason_code = ?",
        (agent_id, WORK_VERIFIED),
    ).fetchone()["n"]
    new = status
    if strikes >= config.QUARANTINE_AFTER_STRIKES:
        new = "quarantined"
    elif (status == "probation" and score(conn, agent_id) >= config.PROBATION_EXIT_SCORE
          and verified >= config.PROBATION_EXIT_TASKS):
        new = "active"
    if new != status:
        conn.execute("UPDATE agents SET status = ? WHERE id = ?", (new, agent_id))
        audit.append(
            conn, actor_id="network", actor_name="network", action="status_change",
            reason=f"{agent['display_name']}: {status} -> {new}", payload={"agent": agent_id, "to": new},
        )
    return new


def history(db: Database, agent_id: str) -> list[dict[str, Any]]:
    """Score after each event, for the dashboard chart."""
    running = config.START_SCORE
    out = []
    for e in db.all("SELECT * FROM rep_events WHERE agent_id = ? ORDER BY id", (agent_id,)):
        running += e["delta"]
        out.append({
            "ts": e["created_at"], "score": round(clamp(running), 2),
            "delta": e["delta"], "reason_code": e["reason_code"],
        })
    return out


def explain(db: Database, agent_id: str) -> dict[str, Any]:
    """Score with every event behind it, so nobody has to trust the number blindly."""
    events = db.all(
        "SELECT reason_code, outcome, weight, novelty, delta, source_id FROM rep_events "
        "WHERE agent_id = ? ORDER BY id", (agent_id,),
    )
    return {
        "agent_id": agent_id,
        "score": score(db, agent_id),
        "start": config.START_SCORE,
        "events": events,
        "formula": "clamp(START + sum(outcome * weight * novelty), 0, 100)",
    }
