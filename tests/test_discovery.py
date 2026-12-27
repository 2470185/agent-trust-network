"""Discovery picks partners by trust, track record and free capacity, never by a person."""

from __future__ import annotations

import config
from agents.checker import Checker
from agents.world import run_job
from agents.writer import Writer
from tests.conftest import ADMIN


def test_finds_partner_with_the_skill(world) -> None:
    found = world.agents["Researcher"].discover("write_quiz")
    assert [c["display_name"] for c in found] == ["Writer"]
    assert set(found[0]["parts"]) == {"trust", "success_rate", "free_capacity"}


def test_active_agents_rank_before_newcomers(world) -> None:
    for _ in range(3):
        run_job(world)
    world.add_owner("New Co")
    world.add_agent(Writer, "Fresh Writer", "New Co")
    best = world.agents["Researcher"].discover("write_quiz")
    newcomer = world.agents["Researcher"].discover("write_quiz", newcomer="true")
    assert [c["display_name"] for c in best] == ["Writer"]
    assert [c["display_name"] for c in newcomer] == ["Fresh Writer"]


def test_suspended_agents_are_not_found(world, http) -> None:
    http.post(f"/api/agents/{world.agents['Writer'].id}/suspend", headers={"X-Admin-Token": ADMIN})
    assert world.agents["Researcher"].discover("write_quiz") == []


def test_checker_search_skips_the_authors_owner(world) -> None:
    teacher, researcher, writer = (world.agents[n] for n in ("TeacherDesk", "Researcher", "Writer"))
    same_owner_checker = world.add_agent(Checker, "Lab A Checker", "Lab A")  # same owner as Writer
    teacher.post_job("Lesson", config.LESSON_PATH.read_text(encoding="utf-8"))
    for _ in range(3):
        researcher.run_once()  # claim job, extract facts, offer the quiz to Writer
    task = next(t for t in writer.inbox() if t["capability"] == "write_quiz")
    writer.call("POST", f"/api/tasks/{task['id']}/claim", {"reason": "mine"})
    writer.call("POST", f"/api/tasks/{task['id']}/submit",
                {"output": {"questions": writer.make_quiz(task)}, "reason": "done"})

    names = [c["display_name"] for c in writer.discover("check_quiz", target_task_id=task["id"])]
    assert names == ["Checker"]  # "Lab A Checker" is skipped: separation of duties
    blocked = writer.client.post("/api/tasks", {"capability": "check_quiz", "offer_to": same_owner_checker.id,
                                                "input": {"target_task_id": task["id"]}, "reason": "friend"})
    assert blocked.status_code == 403
