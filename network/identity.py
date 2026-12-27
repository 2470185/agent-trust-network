"""The front door. Every agent request passes these checks, in this order:

1. Network stopped?            -> 423
2. Signed headers present?     -> 401
3. Known agent ID?             -> 401
4. Signature matches its key?  -> 401  (forged or tampered request)
5. Timestamp within 60 s?      -> 401  (stale request)
6. Nonce never used before?    -> 409  (replayed request)
7. Agent and owner in good standing? -> 403
8. Action allowed for this agent?    -> 403
9. Under its rate limit?             -> 429

Every refusal is written to the audit log, so people can see attacks as they happen.
"""

from __future__ import annotations

import secrets
import time
import unicodedata
from dataclasses import dataclass
from typing import Any

from fastapi import HTTPException, Request

import config
from agentsdk.signing import (
    HEADER_AGENT,
    HEADER_NONCE,
    HEADER_SIGNATURE,
    HEADER_TIMESTAMP,
    request_message,
    verify,
)
from network import audit, control
from network.db import Database, from_json, now

ALL_PERMISSIONS = {"discover", "post_task", "claim_task", "submit", "review"}


@dataclass
class Caller:
    agent: dict[str, Any]
    owner: dict[str, Any]
    body: bytes
    signature: str

    @property
    def id(self) -> str:
        return self.agent["id"]

    @property
    def name(self) -> str:
        return self.agent["display_name"]

    @property
    def permissions(self) -> list[str]:
        return from_json(self.agent["permissions"])

    @property
    def capabilities(self) -> list[str]:
        return from_json(self.agent["capabilities"])


def signed_path(request: Request) -> str:
    query = request.url.query
    return request.url.path + (f"?{query}" if query else "")


def refuse(db: Database, *, actor_id: str, actor_name: str, action: str, status: int, why: str) -> None:
    """Log the refusal, then stop the request."""
    audit.record(
        db, actor_id=actor_id, actor_name=actor_name, action=action,
        reason=why, result="refused", status_code=status,
    )
    raise HTTPException(status_code=status, detail=why)


def require(permission: str):
    """FastAPI dependency: `caller: Caller = Depends(require("submit"))`."""

    async def dependency(request: Request) -> Caller:
        return await authenticate(request, permission)

    return dependency


async def authenticate(request: Request, permission: str) -> Caller:
    db: Database = request.app.state.db
    action = f"{request.method} {request.url.path}"
    body = await request.body()
    agent_id = request.headers.get(HEADER_AGENT, "")
    timestamp = request.headers.get(HEADER_TIMESTAMP, "")
    nonce = request.headers.get(HEADER_NONCE, "")
    signature = request.headers.get(HEADER_SIGNATURE, "")
    agent = db.one("SELECT * FROM agents WHERE id = ?", (agent_id,)) if agent_id else None
    unverified_name = f"unverified (claims {agent['display_name']})" if agent else "unverified"

    if control.is_stopped(db):
        refuse(db, actor_id=agent_id or "unknown", actor_name=unverified_name, action=action,
               status=423, why="Network is stopped by a human operator.")
    if not (agent_id and timestamp and nonce and signature):
        refuse(db, actor_id=agent_id or "unknown", actor_name=unverified_name, action=action,
               status=401, why="Missing signature headers.")
    if agent is None:
        refuse(db, actor_id=agent_id, actor_name=unverified_name, action=action,
               status=401, why="Unknown agent ID.")
    message = request_message(request.method, signed_path(request), body, timestamp, nonce)
    if not verify(agent["public_key"], message, signature):
        # The signature proves nothing about who sent this, so nobody's reputation changes.
        refuse(db, actor_id=agent_id, actor_name=unverified_name, action=action, status=401,
               why=f"Signature does not match {agent['display_name']}'s key: forged or tampered request.")
    try:
        skew = abs(time.time() - int(timestamp))
    except ValueError:
        skew = float("inf")
    if skew > config.MAX_CLOCK_SKEW_SECONDS:
        refuse(db, actor_id=agent_id, actor_name=agent["display_name"], action=action,
               status=401, why="Request timestamp is too old or in the future.")
    if not _use_nonce(db, agent_id, nonce):
        refuse(db, actor_id=agent_id, actor_name=unverified_name, action=action, status=409,
               why="Nonce already used: this exact signed request was replayed.")

    owner = db.one("SELECT * FROM owners WHERE id = ?", (agent["owner_id"],)) or {}
    if owner.get("suspended"):
        refuse(db, actor_id=agent_id, actor_name=agent["display_name"], action=action, status=403,
               why=f"Owner '{owner['name']}' is suspended by a human operator.")
    if agent["status"] in ("suspended", "quarantined"):
        refuse(db, actor_id=agent_id, actor_name=agent["display_name"], action=action, status=403,
               why=f"Agent is {agent['status']}.")
    if permission not in from_json(agent["permissions"]):
        refuse(db, actor_id=agent_id, actor_name=agent["display_name"], action=action,
               status=403, why=f"Agent lacks the '{permission}' permission.")
    limiter = request.app.state.limiter
    if not limiter.allow(f"agent:{agent_id}", config.RATE_LIMIT_CAPACITY, config.RATE_LIMIT_REFILL_PER_SECOND):
        refuse(db, actor_id=agent_id, actor_name=agent["display_name"], action=action,
               status=429, why="Rate limit reached.")
    return Caller(agent=agent, owner=owner, body=body, signature=signature)


def _use_nonce(db: Database, agent_id: str, nonce: str) -> bool:
    """Store the nonce; False if it was already used. Old nonces are pruned."""
    with db.transaction() as conn:
        conn.execute("DELETE FROM nonces WHERE ts < ?", (now() - 10 * config.MAX_CLOCK_SKEW_SECONDS,))
        exists = conn.execute(
            "SELECT 1 FROM nonces WHERE agent_id = ? AND nonce = ?", (agent_id, nonce)
        ).fetchone()
        if exists:
            return False
        conn.execute("INSERT INTO nonces (agent_id, nonce, ts) VALUES (?,?,?)", (agent_id, nonce, now()))
        return True


def check_admin(request: Request) -> None:
    """Control routes need the admin token from .env; agent keys cannot call them."""
    expected = request.app.state.admin_token
    given = request.headers.get("X-Admin-Token", "")
    if not expected:
        raise HTTPException(503, "Admin token not set. Run: python run.py setup")
    if not secrets.compare_digest(given, expected):
        audit.record(request.app.state.db, actor_id="admin", actor_name="admin",
                     action=f"{request.method} {request.url.path}",
                     reason="Wrong or missing admin token.", result="refused", status_code=401)
        raise HTTPException(401, "Wrong or missing admin token.")


# --- Look-alike names --------------------------------------------------------------------

_CONFUSABLES = str.maketrans({
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "у": "y", "х": "x", "і": "i", "ј": "j",
    "ѕ": "s", "ԁ": "d", "һ": "h", "κ": "k", "ο": "o", "α": "a", "ε": "e", "ρ": "p", "ν": "v",
    "0": "o", "1": "l", "3": "e", "5": "s", "|": "l",
})


def name_skeleton(name: str) -> str:
    """Reduce a name to what a person sees, so 'Rеsearcher' (Cyrillic е) == 'Researcher'."""
    folded = unicodedata.normalize("NFKC", name).casefold().translate(_CONFUSABLES)
    return "".join(ch for ch in folded if ch.isalnum())
