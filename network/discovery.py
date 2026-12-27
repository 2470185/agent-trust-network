"""Discovery: an agent asks "who can do skill X?" and gets a ranked list with reasons.

Analogy: a food delivery app picking a rider. First filter who can take the order, then
rank by rating, track record and how busy they are.

    rank = W_TRUST * trust + W_SKILL_SUCCESS * success_rate + W_FREE_CAPACITY * free_capacity
"""

from __future__ import annotations

from typing import Any

import config
from network import reputation
from network.db import Database, from_json


def success_rate(db: Database, agent_id: str, capability: str) -> float:
    row = db.one(
        "SELECT SUM(status = 'verified') AS ok, SUM(status = 'failed') AS bad FROM tasks "
        "WHERE assignee_id = ? AND capability = ?",
        (agent_id, capability),
    ) or {}
    ok, bad = row.get("ok") or 0, row.get("bad") or 0
    return 0.5 if ok + bad == 0 else round(ok / (ok + bad), 3)


def open_load(db: Database, agent_id: str) -> int:
    row = db.one(
        "SELECT COUNT(*) AS n FROM tasks WHERE (assignee_id = ? AND status IN ('claimed','submitted')) "
        "OR (offered_to = ? AND status = 'offered')",
        (agent_id, agent_id),
    )
    return int(row["n"]) if row else 0


def discover(
    db: Database,
    *,
    capability: str,
    requester: dict[str, Any],
    newcomer: bool = False,
    exclude_owner_id: str | None = None,
    exclude_ids: tuple[str, ...] = (),
) -> list[dict[str, Any]]:
    """Return eligible partners, best first, with the parts of each rank shown."""
    results = []
    agents = db.all(
        "SELECT a.*, o.name AS owner_name FROM agents a JOIN owners o ON o.id = a.owner_id "
        "WHERE o.suspended = 0 AND a.status IN ('active', 'probation')"
    )
    for agent in agents:
        if capability not in from_json(agent["capabilities"]):
            continue
        if agent["id"] == requester["id"] or agent["id"] in exclude_ids:
            continue
        if exclude_owner_id and agent["owner_id"] == exclude_owner_id:
            continue  # separation of duties: nobody checks their own owner's work
        load = open_load(db, agent["id"])
        if load >= config.MAX_OPEN_TASKS_PER_AGENT:
            continue
        if reputation.free_reputation(db, agent["id"]) < config.DEFAULT_STAKE:
            continue  # cannot cover the deposit for a new task
        trust = reputation.score(db, agent["id"]) / config.MAX_SCORE
        success = success_rate(db, agent["id"], capability)
        capacity = 1 - load / config.MAX_OPEN_TASKS_PER_AGENT
        rank = (config.W_TRUST * trust + config.W_SKILL_SUCCESS * success
                + config.W_FREE_CAPACITY * capacity)
        results.append({
            "agent_id": agent["id"],
            "display_name": agent["display_name"],
            "owner": agent["owner_name"],
            "status": agent["status"],
            "rank": round(rank, 4),
            "parts": {"trust": round(trust, 3), "success_rate": success, "free_capacity": round(capacity, 3)},
        })
    probation = [r for r in results if r["status"] == "probation"]
    active = [r for r in results if r["status"] == "active"]
    # Newcomer slot: only probation agents get a chance at low-stake work.
    # Normal slot: active agents first; probation agents only when no active one can help
    # (this is how a brand-new network gets started).
    chosen = probation if newcomer else (active or probation)
    chosen.sort(key=lambda r: (-r["rank"], r["agent_id"]))
    return chosen
