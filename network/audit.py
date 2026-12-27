"""Hash-chained audit log: the visitor book nobody can tear a page out of.

Each row stores the hash of the row before it. Change or delete one row and every hash after
it stops matching, so verify_chain() points at the exact row that was touched.
"""

from __future__ import annotations

import sqlite3
from typing import Any

from agentsdk.signing import canonical_json, sha256_hex
from network.db import Database, now

GENESIS = "0" * 64


def _row_hash(prev_hash: str, row: dict[str, Any]) -> str:
    fields = {k: row[k] for k in (
        "seq", "ts", "actor_id", "actor_name", "action", "reason",
        "result", "status_code", "payload_hash", "signature",
    )}
    return sha256_hex(prev_hash.encode() + canonical_json(fields))


def append(
    conn: sqlite3.Connection,
    *,
    actor_id: str,
    actor_name: str,
    action: str,
    reason: str,
    result: str = "ok",
    status_code: int = 200,
    payload: Any = None,
    signature: str = "",
) -> int:
    """Add one row inside the caller's transaction. Returns its sequence number."""
    last = conn.execute("SELECT seq, hash FROM audit_log ORDER BY seq DESC LIMIT 1").fetchone()
    seq = (last["seq"] + 1) if last else 1
    prev_hash = last["hash"] if last else GENESIS
    row = {
        "seq": seq,
        "ts": round(now(), 3),
        "actor_id": actor_id,
        "actor_name": actor_name,
        "action": action,
        "reason": reason[:500],
        "result": result,
        "status_code": status_code,
        "payload_hash": sha256_hex(canonical_json(payload)),
        "signature": signature,
    }
    row["prev_hash"] = prev_hash
    row["hash"] = _row_hash(prev_hash, row)
    conn.execute(
        "INSERT INTO audit_log (seq, ts, actor_id, actor_name, action, reason, result, status_code,"
        " payload_hash, signature, prev_hash, hash) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        tuple(row[k] for k in (
            "seq", "ts", "actor_id", "actor_name", "action", "reason", "result",
            "status_code", "payload_hash", "signature", "prev_hash", "hash",
        )),
    )
    return seq


def record(db: Database, **kwargs: Any) -> int:
    """append() in its own transaction, for refusals and one-off events."""
    with db.transaction() as conn:
        return append(conn, **kwargs)


def rep_event_payload(event: dict[str, Any]) -> dict[str, Any]:
    """The fields of a reputation event that the audit log seals."""
    return {k: event[k] for k in (
        "agent_id", "delta", "outcome", "weight", "novelty", "reason_code", "source_id",
    )}


def verify_chain(db: Database) -> dict[str, Any]:
    """Recompute every hash. Also check each reputation event against its sealed log row."""
    prev_hash = GENESIS
    expected_seq = 1
    for row in db.all("SELECT * FROM audit_log ORDER BY seq"):
        if row["seq"] != expected_seq or row["prev_hash"] != prev_hash:
            return {"ok": False, "first_broken_seq": expected_seq}
        if _row_hash(prev_hash, row) != row["hash"]:
            return {"ok": False, "first_broken_seq": row["seq"]}
        prev_hash = row["hash"]
        expected_seq += 1

    for event in db.all("SELECT * FROM rep_events ORDER BY id"):
        sealed = db.one("SELECT payload_hash FROM audit_log WHERE seq = ?", (event["audit_seq"],))
        if not sealed or sealed["payload_hash"] != sha256_hex(canonical_json(rep_event_payload(event))):
            return {"ok": False, "first_broken_seq": event["audit_seq"]}
    return {"ok": True, "first_broken_seq": None}
