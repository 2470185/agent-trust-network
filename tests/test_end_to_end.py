"""The three agents finish one real task together, with no person choosing partners."""

from __future__ import annotations

import config
from agents.world import run_job


def test_three_agents_deliver_a_checked_quiz(world) -> None:
    job = run_job(world)
    assert job["status"] == "verified"
    children = {c["capability"]: c for c in job["children"]}
    assert {k: v["status"] for k, v in children.items()} == {
        "extract_facts": "verified", "write_quiz": "verified", "check_quiz": "verified"}
    ids = {name: world.agents[name].id for name in ("Researcher", "Writer", "Checker")}
    assert children["extract_facts"]["assignee_id"] == ids["Researcher"]
    assert children["write_quiz"]["assignee_id"] == ids["Writer"]
    assert children["check_quiz"]["assignee_id"] == ids["Checker"]
    questions = job["submission"]["output"]["quiz"]["questions"]
    assert len(questions) == config.QUIZ_QUESTIONS
    assert all(q["answer"] in q["options"] for q in questions)


def test_every_step_is_in_the_log_with_a_reason(world, http) -> None:
    run_job(world)
    actions = {row["action"] for row in http.get("/api/dashboard/audit?limit=1000").json()}
    assert {"post_task", "claim", "submit", "discover", "review", "accept", "reputation"} <= actions
    assert all(row["reason"] for row in http.get("/api/dashboard/audit?limit=1000").json())


def test_stakes_are_released_after_the_job(world, http) -> None:
    run_job(world)
    assert all(a["staked"] == 0 for a in http.get("/api/dashboard/agents").json())
