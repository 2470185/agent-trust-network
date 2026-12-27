"""Human control and the dashboard's read-only data. Shapes match web/LOVABLE_PROMPT.md exactly."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request

from network import audit, control, reputation
from network.audit import verify_chain
from network.db import Database, from_json, now, to_json
from network.identity import check_admin
from network.models import AttackResult

router = APIRouter(prefix="/api")


def _db(request: Request) -> Database:
    return request.app.state.db


def iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _admin_log(db: Database, action: str, reason: str, payload: Any = None) -> None:
    audit.record(db, actor_id="admin", actor_name="Human operator", action=action, reason=reason, payload=payload)


# --- Dashboard data (read-only) ---------------------------------------------------------

@router.get("/dashboard/agents")
def dashboard_agents(request: Request) -> list[dict[str, Any]]:
    db = _db(request)
    rows = db.all("SELECT a.*, o.name AS owner_name FROM agents a JOIN owners o ON o.id = a.owner_id "
                  "ORDER BY a.created_at")
    out = []
    for a in rows:
        verified = db.one("SELECT COUNT(*) AS n FROM tasks WHERE assignee_id = ? AND status = 'verified'",
                          (a["id"],))["n"]
        out.append({
            "id": a["id"], "display_name": a["display_name"], "owner": a["owner_name"],
            "capabilities": from_json(a["capabilities"]), "permissions": from_json(a["permissions"]),
            "status": a["status"], "score": reputation.score(db, a["id"]),
            "verified_tasks": verified, "staked": reputation.locked_stake(db, a["id"]),
        })
    return out


@router.get("/dashboard/audit")
def dashboard_audit(request: Request, limit: int = 200) -> list[dict[str, Any]]:
    rows = _db(request).all("SELECT * FROM audit_log ORDER BY seq DESC LIMIT ?", (min(max(limit, 1), 1000),))
    return [{
        "seq": r["seq"], "ts": iso(r["ts"]), "actor_id": r["actor_id"], "actor_name": r["actor_name"],
        "action": r["action"], "reason": r["reason"], "result": r["result"], "status_code": r["status_code"],
    } for r in rows]


@router.get("/audit/verify")
def audit_verify(request: Request) -> dict[str, Any]:
    return verify_chain(_db(request))


@router.get("/dashboard/reputation/{agent_id}")
def dashboard_reputation(agent_id: str, request: Request) -> list[dict[str, Any]]:
    return [{**h, "ts": iso(h["ts"])} for h in reputation.history(_db(request), agent_id)]


@router.get("/dashboard/tasks")
def dashboard_tasks(request: Request) -> list[dict[str, Any]]:
    db = _db(request)
    rows = db.all("SELECT t.*, a.display_name AS assignee_name FROM tasks t "
                  "LEFT JOIN agents a ON a.id = t.assignee_id ORDER BY t.created_at")
    return [{
        "id": r["id"], "parent_id": r["parent_id"], "capability": r["capability"], "status": r["status"],
        "assignee_name": r["assignee_name"] or "", "stake": r["stake"],
    } for r in rows]


@router.get("/dashboard/attacks")
def dashboard_attacks(request: Request) -> list[dict[str, Any]]:
    order = {"impersonation": 0, "fake_reviews": 1, "bad_work": 2}
    rows = [from_json(r["data"]) for r in _db(request).all("SELECT data FROM attack_results")]
    return sorted(rows, key=lambda r: order.get(r["name"], 9))


@router.get("/control")
def control_state(request: Request) -> dict[str, bool]:
    return {"stopped": control.is_stopped(_db(request))}


# --- Human control (admin token) --------------------------------------------------------

@router.post("/control/stop", dependencies=[Depends(check_admin)])
def stop(request: Request) -> dict[str, bool]:
    control.set_stopped(_db(request), True)
    _admin_log(_db(request), "STOP", "Global kill switch pressed: every agent request is refused.")
    return {"ok": True}


@router.post("/control/resume", dependencies=[Depends(check_admin)])
def resume(request: Request) -> dict[str, bool]:
    control.set_stopped(_db(request), False)
    _admin_log(_db(request), "RESUME", "Network resumed by a human operator.")
    return {"ok": True}


def _set_agent_status(db: Database, agent_id: str, status: str) -> dict[str, Any]:
    agent = db.one("SELECT * FROM agents WHERE id = ?", (agent_id,))
    if agent is None:
        raise HTTPException(404, "No such agent.")
    db.execute("UPDATE agents SET status = ? WHERE id = ?", (status, agent_id))
    return agent


@router.post("/agents/{agent_id}/suspend", dependencies=[Depends(check_admin)])
def suspend_agent(agent_id: str, request: Request) -> dict[str, bool]:
    db = _db(request)
    agent = _set_agent_status(db, agent_id, "suspended")
    released = control.release_open_work(db, [agent_id])
    _admin_log(db, "suspend_agent", f"Suspended {agent['display_name']}; {released} open task(s) back on the board.")
    return {"ok": True}


@router.post("/agents/{agent_id}/resume", dependencies=[Depends(check_admin)])
def resume_agent(agent_id: str, request: Request) -> dict[str, bool]:
    db = _db(request)
    agent = _set_agent_status(db, agent_id, "probation")
    with db.transaction() as conn:
        reputation.update_status(conn, agent_id)
    _admin_log(db, "resume_agent", f"Resumed {agent['display_name']}.")
    return {"ok": True}


@router.post("/owners/{owner_id}/suspend", dependencies=[Depends(check_admin)])
def suspend_owner(owner_id: str, request: Request) -> dict[str, bool]:
    db = _db(request)
    owner = db.one("SELECT * FROM owners WHERE id = ?", (owner_id,))
    if owner is None:
        raise HTTPException(404, "No such owner.")
    db.execute("UPDATE owners SET suspended = 1 WHERE id = ?", (owner_id,))
    ids = [a["id"] for a in db.all("SELECT id FROM agents WHERE owner_id = ?", (owner_id,))]
    released = control.release_open_work(db, ids)
    _admin_log(db, "suspend_owner", f"Suspended owner {owner['name']} and {len(ids)} agent(s); "
                                    f"{released} open task(s) back on the board.")
    return {"ok": True}


@router.post("/admin/owners/{owner_id}/anchor", dependencies=[Depends(check_admin)])
def make_anchor(owner_id: str, request: Request) -> dict[str, bool]:
    db = _db(request)
    owner = db.one("SELECT * FROM owners WHERE id = ?", (owner_id,))
    if owner is None:
        raise HTTPException(404, "No such owner.")
    db.execute("UPDATE owners SET is_trust_anchor = 1 WHERE id = ?", (owner_id,))
    _admin_log(db, "trust_anchor", f"Owner {owner['name']} marked as a trust anchor (verified human requester).")
    return {"ok": True}


@router.post("/admin/reset", dependencies=[Depends(check_admin)])
def reset(request: Request) -> dict[str, bool]:
    _db(request).reset()
    _admin_log(_db(request), "reset", "Database wiped for a fresh demo run.")
    return {"ok": True}


@router.post("/admin/attack-results", dependencies=[Depends(check_admin)])
def save_attack(body: AttackResult, request: Request) -> dict[str, bool]:
    _db(request).execute(
        "INSERT INTO attack_results (name, data, created_at) VALUES (?,?,?) "
        "ON CONFLICT(name) DO UPDATE SET data = excluded.data, created_at = excluded.created_at",
        (body.name, to_json(body.model_dump()), now()),
    )
    return {"ok": True}
