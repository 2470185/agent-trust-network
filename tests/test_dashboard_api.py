"""The dashboard routes return exactly the shapes the Lovable UI expects (web/LOVABLE_PROMPT.md)."""

from __future__ import annotations

from agents.world import run_job

AGENT_KEYS = {"id", "display_name", "owner", "capabilities", "permissions", "status", "score",
              "verified_tasks", "staked"}
AUDIT_KEYS = {"seq", "ts", "actor_id", "actor_name", "action", "reason", "result", "status_code"}
TASK_KEYS = {"id", "parent_id", "capability", "status", "assignee_name", "stake"}
REP_KEYS = {"ts", "score", "delta", "reason_code"}


def test_shapes_match_the_contract(world, http) -> None:
    run_job(world)
    agents = http.get("/api/dashboard/agents").json()
    assert agents and all(set(a) == AGENT_KEYS for a in agents)
    audit = http.get("/api/dashboard/audit?limit=200").json()
    assert audit and all(set(r) == AUDIT_KEYS for r in audit)
    assert audit[0]["seq"] > audit[-1]["seq"] and audit[0]["ts"].endswith("Z")
    tasks = http.get("/api/dashboard/tasks").json()
    assert tasks and all(set(t) == TASK_KEYS for t in tasks)
    history = http.get(f"/api/dashboard/reputation/{world.agents['Writer'].id}").json()
    assert history and all(set(h) == REP_KEYS for h in history)
    assert http.get("/api/audit/verify").json() == {"ok": True, "first_broken_seq": None}
    assert http.get("/api/control").json() == {"stopped": False}
    assert http.get("/api/dashboard/attacks").json() == []


def test_dashboard_page_is_served_when_built(http) -> None:
    from network.main import DASHBOARD_DIR

    if not (DASHBOARD_DIR / "index.html").exists():
        return
    page = http.get("/dashboard/")
    assert page.status_code == 200 and "/dashboard/assets/" in page.text
    assert http.get("/", follow_redirects=False).headers["location"] == "/dashboard/"
