"""Routes agents call: register, discover, and the task board (post, claim, submit, review, accept)."""

from __future__ import annotations

import secrets
import time
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import ValidationError

import config
from agentsdk.signing import (
    HEADER_AGENT,
    HEADER_NONCE,
    HEADER_SIGNATURE,
    HEADER_TIMESTAMP,
    agent_id_from_public_key,
    canonical_json,
    request_message,
    verify,
)
from network import audit, control, discovery, reputation
from network.db import Database, from_json, now, to_json
from network.identity import ALL_PERMISSIONS, Caller, _use_nonce, name_skeleton, refuse, require, signed_path
from network.models import AgentCreate, OwnerCreate, ReasonOnly, Review, Submit, TaskCreate
from network.verify import run_check

router = APIRouter(prefix="/api")


def _db(request: Request) -> Database:
    return request.app.state.db


def _task(db: Database, task_id: str) -> dict[str, Any]:
    task = db.one("SELECT * FROM tasks WHERE id = ?", (task_id,))
    if task is None:
        raise HTTPException(404, "No such task.")
    return task


def _agent(db: Database, agent_id: str | None) -> dict[str, Any] | None:
    return db.one("SELECT * FROM agents WHERE id = ?", (agent_id,)) if agent_id else None


def _root(db: Database, task: dict[str, Any]) -> dict[str, Any]:
    while task["parent_id"]:
        task = _task(db, task["parent_id"])
    return task


def _latest_submission(db: Database, task_id: str) -> dict[str, Any] | None:
    return db.one("SELECT * FROM submissions WHERE task_id = ? ORDER BY id DESC LIMIT 1", (task_id,))


def _public_task(db: Database, task: dict[str, Any]) -> dict[str, Any]:
    sub = _latest_submission(db, task["id"])
    children = db.all("SELECT id, capability, status, assignee_id FROM tasks WHERE parent_id = ? "
                      "ORDER BY created_at", (task["id"],))
    return {
        **{k: task[k] for k in ("id", "parent_id", "requester_id", "capability", "status",
                                 "offered_to", "assignee_id", "stake")},
        "input": from_json(task["input"]),
        "children": children,
        "submission": None if sub is None else {
            "agent_id": sub["agent_id"], "output": from_json(sub["output"]),
            "check_ok": bool(sub["check_ok"]), "check_detail": sub["check_detail"],
        },
    }


# --- Owners and agents -------------------------------------------------------------------

@router.post("/owners", status_code=201)
def register_owner(body: OwnerCreate, request: Request) -> dict[str, Any]:
    db = _db(request)
    if not request.app.state.limiter.allow("owner-registration", 20, 0.05):
        raise HTTPException(429, "Too many new owner accounts; try again later.")
    message = canonical_json({"name": body.name, "public_key": body.public_key})
    if not verify(body.public_key, message, body.signature):
        raise HTTPException(401, "Owner signature does not match the public key.")
    owner_id = "o" + agent_id_from_public_key(body.public_key)
    if db.one("SELECT 1 FROM owners WHERE id = ?", (owner_id,)):
        raise HTTPException(409, "Owner already registered.")
    with db.transaction() as conn:
        conn.execute("INSERT INTO owners (id, name, public_key, created_at) VALUES (?,?,?,?)",
                     (owner_id, body.name, body.public_key, now()))
        audit.append(conn, actor_id=owner_id, actor_name=body.name, action="register_owner",
                     reason=f"New owner account '{body.name}'.", payload=body.model_dump())
    return {"id": owner_id}


def profile_message(body: AgentCreate) -> bytes:
    """What an owner signs to vouch for an agent's profile."""
    return canonical_json({
        "display_name": body.display_name, "public_key": body.public_key,
        "capabilities": sorted(body.capabilities), "permissions": sorted(body.permissions),
    })


@router.post("/agents", status_code=201)
async def register_agent(request: Request) -> dict[str, Any]:
    """The new agent signs this request with its own key, proving it holds that key."""
    db = _db(request)
    raw = await request.body()
    try:
        body = AgentCreate.model_validate_json(raw or b"{}")
    except ValidationError as exc:
        problems = [{"loc": list(e["loc"]), "msg": e["msg"]} for e in exc.errors(include_url=False)]
        raise HTTPException(422, problems) from exc
    claimed_id = request.headers.get(HEADER_AGENT, "")
    action = "register_agent"
    if control.is_stopped(db):
        refuse(db, actor_id=claimed_id or "unknown", actor_name="unverified", action=action,
               status=423, why="Network is stopped by a human operator.")
    expected_id = agent_id_from_public_key(body.public_key)
    message = request_message("POST", signed_path(request), raw,
                              request.headers.get(HEADER_TIMESTAMP, ""), request.headers.get(HEADER_NONCE, ""))
    if claimed_id != expected_id or not verify(body.public_key, message,
                                                request.headers.get(HEADER_SIGNATURE, "")):
        existing = _agent(db, expected_id)
        target = f" (the key belongs to {existing['display_name']})" if existing else ""
        refuse(db, actor_id=claimed_id or "unknown", actor_name="unverified", action=action, status=401,
               why=f"Registration not signed by the key it names{target}: cannot prove key ownership.")
    try:
        skew = abs(time.time() - int(request.headers.get(HEADER_TIMESTAMP, "0")))
    except ValueError:
        skew = float("inf")
    if skew > config.MAX_CLOCK_SKEW_SECONDS or not _use_nonce(db, expected_id, request.headers.get(HEADER_NONCE, "")):
        refuse(db, actor_id=expected_id, actor_name="unverified", action=action, status=409,
               why="Stale or replayed registration request.")

    owner = db.one("SELECT * FROM owners WHERE id = ?", (body.owner_id,))
    if owner is None or owner["suspended"]:
        refuse(db, actor_id=expected_id, actor_name=body.display_name, action=action,
               status=403, why="Unknown or suspended owner.")
    if not verify(owner["public_key"], profile_message(body), body.owner_signature):
        refuse(db, actor_id=expected_id, actor_name=body.display_name, action=action,
               status=401, why="Owner did not sign this profile.")
    if not set(body.permissions) <= ALL_PERMISSIONS:
        raise HTTPException(422, f"Unknown permissions: {set(body.permissions) - ALL_PERMISSIONS}")
    if _agent(db, expected_id):
        refuse(db, actor_id=expected_id, actor_name=body.display_name, action=action,
               status=409, why="This key is already registered to an agent.")
    count = db.one("SELECT COUNT(*) AS n FROM agents WHERE owner_id = ?", (owner["id"],))["n"]
    if count >= config.MAX_AGENTS_PER_OWNER:
        refuse(db, actor_id=expected_id, actor_name=body.display_name, action=action, status=429,
               why=f"Owner '{owner['name']}' already has {count} agents (limit {config.MAX_AGENTS_PER_OWNER}).")
    skeleton = name_skeleton(body.display_name)
    for other in db.all("SELECT id, display_name FROM agents"):
        if name_skeleton(other["display_name"]) == skeleton:
            refuse(db, actor_id=expected_id, actor_name=body.display_name, action=action, status=409,
                   why=f"Name '{body.display_name}' looks like existing agent '{other['display_name']}'.")
    with db.transaction() as conn:
        conn.execute(
            "INSERT INTO agents (id, display_name, owner_id, public_key, capabilities, permissions, "
            "status, owner_signature, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
            (expected_id, body.display_name, owner["id"], body.public_key, to_json(body.capabilities),
             to_json(sorted(body.permissions)), "probation", body.owner_signature, now()),
        )
        audit.append(conn, actor_id=expected_id, actor_name=body.display_name, action="register_agent",
                     reason=f"Owner '{owner['name']}' registered '{body.display_name}' with skills "
                            f"{body.capabilities}.", payload=body.model_dump(),
                     signature=request.headers.get(HEADER_SIGNATURE, ""))
    return {"id": expected_id, "status": "probation"}


@router.get("/agents/{agent_id}/reputation")
def agent_reputation(agent_id: str, request: Request, caller: Caller = Depends(require("discover"))):
    if not _agent(_db(request), agent_id):
        raise HTTPException(404, "No such agent.")
    return reputation.explain(_db(request), agent_id)


# --- Discovery ----------------------------------------------------------------------------

@router.get("/discover")
def discover(request: Request, capability: str, newcomer: bool = False, target_task_id: str | None = None,
             exclude: str = "", caller: Caller = Depends(require("discover"))) -> dict[str, Any]:
    db = _db(request)
    exclude_owner = None
    if target_task_id:  # looking for a checker: never the worker's own owner
        worker = _agent(db, _task(db, target_task_id)["assignee_id"])
        exclude_owner = worker["owner_id"] if worker else None
    candidates = discovery.discover(
        db, capability=capability, requester=caller.agent, newcomer=newcomer,
        exclude_owner_id=exclude_owner, exclude_ids=tuple(x for x in exclude.split(",") if x),
    )
    top = candidates[0] if candidates else None
    audit.record(db, actor_id=caller.id, actor_name=caller.name, action="discover",
                 reason=f"Looking for '{capability}'{' (newcomer slot)' if newcomer else ''}: "
                        + (f"top match {top['display_name']} rank {top['rank']} {top['parts']}" if top
                           else "no eligible agent"),
                 payload={"capability": capability, "results": [c["agent_id"] for c in candidates]},
                 signature=caller.signature)
    return {"capability": capability, "candidates": candidates}


# --- Task board ---------------------------------------------------------------------------

@router.post("/tasks", status_code=201)
def post_task(body: TaskCreate, request: Request, caller: Caller = Depends(require("post_task"))):
    db = _db(request)
    task_input = dict(body.input)
    parent_id = body.parent_id
    if body.capability == "check_quiz":
        # A check hangs under the same job as the quiz it checks; only the quiz author asks for it.
        target = _task(db, str(task_input.get("target_task_id", "")))
        if target["status"] != "submitted" or target["capability"] != "write_quiz":
            raise HTTPException(409, "Only submitted quiz work can be sent for checking.")
        if caller.id != target["assignee_id"]:
            raise HTTPException(403, "Only the quiz author can ask for its check.")
        if not body.offer_to:
            raise HTTPException(422, "A check must be offered to a chosen checker.")
        worker, checker = caller.agent, _agent(db, body.offer_to)
        if checker and checker["owner_id"] == worker["owner_id"]:
            refuse(db, actor_id=caller.id, actor_name=caller.name, action="post_task", status=403,
                   why=f"Separation of duties: {checker['display_name']} has the same owner as the author.")
        parent_id = target["parent_id"] or target["id"]
        task_input["lesson_text"] = from_json(_root(db, target)["input"]).get("lesson_text", "")
        task_input["facts"] = from_json(target["input"]).get("facts", [])
    elif parent_id:
        parent = _task(db, parent_id)
        if parent["assignee_id"] != caller.id or parent["status"] != "claimed":
            raise HTTPException(403, "Only the agent working on the parent task can split it.")
        # Sub-tasks always carry the job's original lesson, so code checks use the real text.
        task_input["lesson_text"] = from_json(_root(db, parent)["input"]).get("lesson_text", "")
    elif not task_input.get("lesson_text"):
        raise HTTPException(422, "A new job needs input.lesson_text.")

    if body.offer_to:
        target_agent = _agent(db, body.offer_to)
        if (target_agent is None or target_agent["status"] not in ("active", "probation")
                or body.capability not in from_json(target_agent["capabilities"])):
            raise HTTPException(409, "That agent cannot take this task.")
        if body.offer_to == caller.id and not parent_id:
            raise HTTPException(409, "An agent cannot post a new job to itself.")

    task_id = "t" + secrets.token_hex(4)
    with db.transaction() as conn:
        conn.execute(
            "INSERT INTO tasks (id, parent_id, requester_id, capability, input, status, offered_to, "
            "stake, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
            (task_id, parent_id, caller.id, body.capability, to_json(task_input),
             "offered" if body.offer_to else "open", body.offer_to, config.DEFAULT_STAKE, now()),
        )
        to_name = (_agent(db, body.offer_to) or {}).get("display_name", "anyone")
        audit.append(conn, actor_id=caller.id, actor_name=caller.name, action="post_task",
                     reason=f"{body.reason} [{body.capability} -> {to_name}]",
                     payload={"task_id": task_id, **body.model_dump()}, signature=caller.signature)
    return {"id": task_id}


@router.get("/tasks/inbox")
def inbox(request: Request, caller: Caller = Depends(require("discover"))) -> list[dict[str, Any]]:
    db = _db(request)
    rows = db.all("SELECT * FROM tasks WHERE (offered_to = ? AND status = 'offered') "
                  "OR (assignee_id = ? AND status IN ('claimed', 'submitted')) ORDER BY created_at",
                  (caller.id, caller.id))
    return [_public_task(db, r) for r in rows]


@router.get("/tasks/mine")
def my_jobs(request: Request, caller: Caller = Depends(require("discover"))) -> list[dict[str, Any]]:
    """Tasks this agent posted, so a requester can follow its jobs."""
    db = _db(request)
    rows = db.all("SELECT * FROM tasks WHERE requester_id = ? ORDER BY created_at", (caller.id,))
    return [_public_task(db, r) for r in rows]


@router.get("/tasks/{task_id}")
def get_task(task_id: str, request: Request, caller: Caller = Depends(require("discover"))):
    db = _db(request)
    return _public_task(db, _task(db, task_id))


@router.post("/tasks/{task_id}/claim")
def claim(task_id: str, body: ReasonOnly, request: Request, caller: Caller = Depends(require("claim_task"))):
    db = _db(request)
    task = _task(db, task_id)
    if task["status"] == "offered" and task["offered_to"] != caller.id:
        raise HTTPException(403, "This task was offered to another agent.")
    if task["status"] not in ("offered", "open"):
        raise HTTPException(409, f"Task is {task['status']}.")
    if task["capability"] not in caller.capabilities:
        raise HTTPException(403, "Agent does not have this skill.")
    free = reputation.free_reputation(db, caller.id)
    if free < task["stake"]:
        refuse(db, actor_id=caller.id, actor_name=caller.name, action="claim", status=409,
               why=f"Not enough free reputation to stake {task['stake']:g} (has {free:g}).")
    with db.transaction() as conn:
        conn.execute("UPDATE tasks SET status = 'claimed', assignee_id = ? WHERE id = ?", (caller.id, task_id))
        audit.append(conn, actor_id=caller.id, actor_name=caller.name, action="claim",
                     reason=f"{body.reason} [stakes {task['stake']:g} reputation]",
                     payload={"task_id": task_id}, signature=caller.signature)
    return {"ok": True, "staked": task["stake"]}


def _penalise_failure(conn, task: dict[str, Any], worker: dict[str, Any], detail: str) -> None:
    reputation.add_event(conn, agent=worker, outcome=config.OUTCOME_FAILED,
                         reason_code=reputation.WORK_FAILED, why=detail, source_id=task["id"])
    if task["stake"] > 0:
        reputation.add_event(conn, agent=worker, outcome=-task["stake"], reason_code=reputation.STAKE_BURNED,
                             why=f"Deposit lost on {task['id']}.", source_id=task["id"])


@router.post("/tasks/{task_id}/submit")
def submit(task_id: str, body: Submit, request: Request, caller: Caller = Depends(require("submit"))):
    db = _db(request)
    task = _task(db, task_id)
    if task["assignee_id"] != caller.id:
        if task["assignee_id"]:
            owner = (_agent(db, task["assignee_id"]) or {}).get("display_name", "another agent")
            why = f"Tried to submit work on {owner}'s task to take its credit."
            with db.transaction() as conn:
                audit.append(conn, actor_id=caller.id, actor_name=caller.name, action="submit",
                             reason=why, result="refused", status_code=403, signature=caller.signature)
                reputation.add_event(conn, agent=caller.agent, outcome=config.OUTCOME_CHEATING,
                                     reason_code=reputation.CHEATING, why=why, source_id=task_id)
            raise HTTPException(403, why)
        raise HTTPException(409, "Claim the task before submitting.")
    if task["status"] != "claimed":
        raise HTTPException(409, f"Task is {task['status']}.")
    if task["capability"] == "check_quiz":
        raise HTTPException(400, "Checks are submitted as a review of the quiz task.")

    task_input = from_json(task["input"])
    output = body.output
    if task["capability"] == "quiz_pipeline":
        kids = {c["id"]: c for c in db.all("SELECT * FROM tasks WHERE parent_id = ?", (task_id,))}
        quiz_task, facts_task = kids.get(output.get("quiz_task_id")), kids.get(output.get("facts_task_id"))
        if not (quiz_task and facts_task and quiz_task["status"] == "verified"
                and facts_task["status"] == "verified"):
            raise HTTPException(409, "Final output must point to verified facts and quiz sub-tasks.")
        output = {**output, "quiz": from_json(_latest_submission(db, quiz_task["id"])["output"])}
        ok, detail = True, "Built from verified sub-tasks."
    else:
        result = run_check(task["capability"], task_input, output)
        ok, detail = result.ok, result.detail

    new_status = ("verified" if task["capability"] == "extract_facts" else "submitted") if ok else "failed"
    with db.transaction() as conn:
        conn.execute("INSERT INTO submissions (task_id, agent_id, output, check_ok, check_detail, signature, "
                     "created_at) VALUES (?,?,?,?,?,?,?)",
                     (task_id, caller.id, to_json(output), int(ok), detail, caller.signature, now()))
        conn.execute("UPDATE tasks SET status = ? WHERE id = ?", (new_status, task_id))
        audit.append(conn, actor_id=caller.id, actor_name=caller.name, action="submit",
                     reason=f"{body.reason} [code check: {detail}]", result="ok" if ok else "refused",
                     status_code=200 if ok else 422, payload={"task_id": task_id, "output": output},
                     signature=caller.signature)
        if not ok:
            _penalise_failure(conn, task, caller.agent, detail)
    return {"ok": ok, "status": new_status, "check": detail}


@router.post("/tasks/{task_id}/review")
def review(task_id: str, body: Review, request: Request, caller: Caller = Depends(require("review"))):
    db = _db(request)
    if not request.app.state.limiter.allow(f"review:{caller.id}", config.REVIEW_LIMIT_PER_HOUR,
                                           config.REVIEW_LIMIT_PER_HOUR / 3600):
        refuse(db, actor_id=caller.id, actor_name=caller.name, action="review", status=429,
               why="Review rate limit reached.")
    target = _task(db, task_id)
    check = db.one("SELECT * FROM tasks WHERE capability = 'check_quiz' AND assignee_id = ? "
                   "AND status = 'claimed' AND json_extract(input, '$.target_task_id') = ?",
                   (caller.id, task_id))
    if check is None:
        worker = (_agent(db, target["assignee_id"]) or {}).get("display_name", "nobody")
        why = f"Review of {worker}'s work without being assigned to check it (no shared task)."
        with db.transaction() as conn:
            audit.append(conn, actor_id=caller.id, actor_name=caller.name, action="review",
                         reason=why, result="refused", status_code=403, signature=caller.signature)
            reputation.add_event(conn, agent=caller.agent, outcome=config.OUTCOME_CHEATING,
                                 reason_code=reputation.CHEATING, why=why, source_id=task_id)
        raise HTTPException(403, why)
    if target["status"] != "submitted":
        raise HTTPException(409, f"Target task is {target['status']}.")
    sub = _latest_submission(db, task_id)
    code_ok = bool(sub and sub["check_ok"])
    correct = (body.verdict == "approve") == code_ok
    with db.transaction() as conn:
        conn.execute("INSERT INTO reviews (task_id, reviewer_id, target_id, verdict, reason, signature, created_at)"
                     " VALUES (?,?,?,?,?,?,?)",
                     (task_id, caller.id, target["assignee_id"], body.verdict, body.reason, caller.signature, now()))
        conn.execute("INSERT INTO submissions (task_id, agent_id, output, check_ok, check_detail, signature, "
                     "created_at) VALUES (?,?,?,?,?,?,?)",
                     (check["id"], caller.id, to_json(body.model_dump()), int(correct),
                      "Verdict matches the code check." if correct else "Verdict contradicts the code check.",
                      caller.signature, now()))
        audit.append(conn, actor_id=caller.id, actor_name=caller.name, action="review",
                     reason=f"{body.verdict}: {body.reason}", payload={"task_id": task_id, **body.model_dump()},
                     signature=caller.signature)
        if correct and body.verdict == "approve":
            conn.execute("UPDATE tasks SET status = 'verified' WHERE id = ?", (check["id"],))
            if target["parent_id"]:  # a top-level job stays 'submitted' until its requester accepts it
                conn.execute("UPDATE tasks SET status = 'verified' WHERE id = ?", (task_id,))
        elif not correct:
            conn.execute("UPDATE tasks SET status = 'failed' WHERE id = ?", (check["id"],))
            _penalise_failure(conn, check, caller.agent, "Rejected work that passed every code check.")
    return {"ok": True, "verdict": body.verdict, "verdict_correct": correct}


@router.post("/tasks/{task_id}/accept")
def accept(task_id: str, body: ReasonOnly, request: Request, caller: Caller = Depends(require("post_task"))):
    """The requester accepts the finished job; everyone with verified work in it earns trust."""
    db = _db(request)
    task = _task(db, task_id)
    if task["requester_id"] != caller.id or task["parent_id"]:
        raise HTTPException(403, "Only the requester of a top-level job can accept it.")
    if task["status"] != "submitted":
        raise HTTPException(409, f"Job is {task['status']}.")
    if task["capability"] == "write_quiz" and not db.one(
            "SELECT 1 FROM tasks WHERE capability = 'check_quiz' AND status = 'verified' "
            "AND json_extract(input, '$.target_task_id') = ?", (task_id,)):
        raise HTTPException(409, "A quiz job needs an independent check before it can be accepted.")
    tree, frontier = [task], [task["id"]]
    while frontier:
        kids = db.all(f"SELECT * FROM tasks WHERE parent_id IN ({','.join('?' * len(frontier))})",  # noqa: S608
                      tuple(frontier))
        tree += kids
        frontier = [k["id"] for k in kids]
    rewards = []
    with db.transaction() as conn:
        conn.execute("UPDATE tasks SET status = 'verified' WHERE id = ?", (task_id,))
        audit.append(conn, actor_id=caller.id, actor_name=caller.name, action="accept",
                     reason=body.reason, payload={"task_id": task_id}, signature=caller.signature)
        workers: dict[str, dict[str, Any]] = {}
        for t in tree:
            if t["assignee_id"] and (t["status"] == "verified" or t["id"] == task_id):
                workers.setdefault(t["assignee_id"], _agent(db, t["assignee_id"]))
        for worker in workers.values():
            weight = reputation.requester_weight(conn, caller.agent, worker)
            nov = reputation.novelty(conn, worker["id"], caller.agent["owner_id"])
            delta = reputation.add_event(
                conn, agent=worker, outcome=config.OUTCOME_VERIFIED, weight=weight, novelty_value=nov,
                reason_code=reputation.WORK_VERIFIED, source_id=task_id,
                why=f"Verified work in job {task_id}, accepted by {caller.name}.",
            )
            rewards.append({"agent": worker["display_name"], "delta": delta, "weight": weight, "novelty": nov})
    return {"ok": True, "rewards": rewards}
