"""Human control: the kill switch and suspensions are enforced by the server."""

from __future__ import annotations

import config
from tests.conftest import ADMIN


def admin(http, path: str, token: str = ADMIN):
    return http.post(path, headers={"X-Admin-Token": token})


def test_stop_refuses_every_agent_and_resume_restores(world, http) -> None:
    assert admin(http, "/api/control/stop").json() == {"ok": True}
    assert http.get("/api/control").json() == {"stopped": True}
    for agent in world.agents.values():
        assert agent.client.get("/api/tasks/inbox").status_code == 423
    admin(http, "/api/control/resume")
    assert world.agents["Researcher"].client.get("/api/tasks/inbox").status_code == 200


def test_control_needs_the_admin_token(world, http) -> None:
    assert admin(http, "/api/control/stop", token="wrong").status_code == 401
    assert http.post("/api/control/stop").status_code == 401
    assert http.get("/api/control").json() == {"stopped": False}


def test_agent_keys_cannot_press_stop(world) -> None:
    response = world.agents["Researcher"].client.post("/api/control/stop", {})
    assert response.status_code == 401


def test_suspend_agent_releases_its_work(world, http) -> None:
    teacher, researcher = world.agents["TeacherDesk"], world.agents["Researcher"]
    job_id = teacher.post_job("Lesson", config.LESSON_PATH.read_text(encoding="utf-8"))
    researcher.run_once()  # claims the job
    admin(http, f"/api/agents/{researcher.id}/suspend")
    assert researcher.client.get("/api/tasks/inbox").status_code == 403
    assert teacher.job(job_id)["status"] == "open"
    admin(http, f"/api/agents/{researcher.id}/resume")
    assert researcher.client.get("/api/tasks/inbox").status_code == 200


def test_suspend_owner_stops_all_its_agents(world, http) -> None:
    admin(http, f"/api/owners/{world.owners['Lab A'].id}/suspend")
    assert world.agents["Researcher"].client.get("/api/tasks/inbox").status_code == 403
    assert world.agents["Writer"].client.get("/api/tasks/inbox").status_code == 403
    assert world.agents["Checker"].client.get("/api/tasks/inbox").status_code == 200


def test_actions_need_a_reason(world) -> None:
    response = world.agents["TeacherDesk"].client.post(
        "/api/tasks", {"capability": "quiz_pipeline", "input": {"lesson_text": "a"}})
    assert response.status_code == 422
