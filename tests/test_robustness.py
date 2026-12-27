"""Bad input gets a clear 4xx answer, never a crash (500)."""

from __future__ import annotations

import pytest

import config


@pytest.fixture()
def live_job(world):
    teacher, researcher = world.agents["TeacherDesk"], world.agents["Researcher"]
    job_id = teacher.post_job("Lesson", config.LESSON_PATH.read_text(encoding="utf-8"))
    researcher.run_once()
    return job_id


def test_bad_requests_never_crash(world, live_job, http) -> None:
    researcher, writer, checker, teacher = (world.agents[n] for n in ("Researcher", "Writer", "Checker", "TeacherDesk"))
    attempts = [
        researcher.client.post("/api/tasks/nope/claim", {"reason": "claim a ghost"}),
        researcher.client.get("/api/tasks/nope"),
        researcher.client.post(f"/api/tasks/{live_job}/submit", {"output": "not a dict", "reason": "bad"}),
        researcher.client.post(f"/api/tasks/{live_job}/submit", {"output": {}, "reason": "empty"}),
        researcher.client.post(f"/api/tasks/{live_job}/submit", {"output": {}, "reason": "ok", "extra": 1}),
        checker.client.post(f"/api/tasks/{live_job}/review", {"verdict": "maybe", "reason": "unsure"}),
        writer.client.post(f"/api/tasks/{live_job}/accept", {"reason": "not mine"}),
        teacher.client.post(f"/api/tasks/{live_job}/accept", {"reason": "too early"}),
        researcher.client.get("/api/discover"),
        researcher.client.post("/api/tasks", {"capability": "check_quiz", "input": {}, "reason": "no target"}),
        researcher.client.post("/api/tasks", {"capability": "write_quiz", "input": {}, "reason": "no lesson"}),
        researcher.client.post("/api/tasks", {"capability": "write_quiz", "parent_id": "nope", "input": {},
                                              "reason": "no parent"}),
        http.post("/api/agents", content=b"not json", headers={"Content-Type": "application/json"}),
        http.post("/api/owners", json={"name": "x"}),
        http.get("/api/dashboard/reputation/unknown"),
    ]
    codes = [r.status_code for r in attempts]
    assert all(400 <= c < 500 or c == 200 for c in codes), codes
    assert 500 not in codes


def test_double_claim_is_refused(world, live_job) -> None:
    again = world.agents["Researcher"].client.post(f"/api/tasks/{live_job}/claim", {"reason": "again"})
    assert again.status_code == 409


def test_offer_to_wrong_agent_is_refused(world) -> None:
    teacher, checker = world.agents["TeacherDesk"], world.agents["Checker"]
    response = teacher.client.post("/api/tasks", {
        "capability": "quiz_pipeline", "offer_to": checker.id, "reason": "wrong skill",
        "input": {"lesson_text": "x"}})
    assert response.status_code == 409
