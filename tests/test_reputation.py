"""Trust: earned from verified work, weighted by who vouches, lost faster than gained."""

from __future__ import annotations

import pytest

import config
from agents.world import run_job
from network import reputation


def test_new_agents_start_at_ten_on_probation(world, http) -> None:
    agents = {a["display_name"]: a for a in http.get("/api/dashboard/agents").json()}
    assert agents["Writer"]["score"] == config.START_SCORE
    assert agents["Writer"]["status"] == "probation"


def test_rewards_follow_the_formula(world, http) -> None:
    writer = world.agents["Writer"].id
    run_job(world)
    run_job(world)
    # anchor weight 1.0; novelty 1 then 1/sqrt(2)
    expected = config.START_SCORE + config.OUTCOME_VERIFIED * (1 + 2 ** -0.5)
    assert world.score(writer) == pytest.approx(expected, abs=0.01)


def test_three_jobs_end_probation(world) -> None:
    for _ in range(3):
        run_job(world)
    for name in ("Researcher", "Writer", "Checker"):
        assert world.status(world.agents[name].id) == "active"


def test_requester_weight_rules(world, db) -> None:
    with db.transaction() as conn:
        agents = {r["display_name"]: dict(r) for r in conn.execute("SELECT * FROM agents")}
        teacher, researcher, writer = agents["TeacherDesk"], agents["Researcher"], agents["Writer"]
        assert reputation.requester_weight(conn, teacher, writer) == 1.0  # trust anchor
        assert reputation.requester_weight(conn, researcher, writer) == 0.0  # same owner
        conn.execute("UPDATE agents SET status = 'active' WHERE id = ?", (researcher["id"],))
        researcher["status"] = "active"
        checker = agents["Checker"]
        assert reputation.requester_weight(conn, researcher, checker) == pytest.approx(10 / 50)
        researcher["status"] = "probation"
        assert reputation.requester_weight(conn, researcher, checker) == 0.0  # probation vouches nothing


def test_score_is_clamped_and_derived_from_events(world, db) -> None:
    writer = world.agents["Writer"]
    with db.transaction() as conn:
        agent = dict(conn.execute("SELECT * FROM agents WHERE id = ?", (writer.id,)).fetchone())
        for _ in range(2):
            reputation.add_event(conn, agent=agent, outcome=-30, reason_code="test", why="test")
    assert reputation.score(db, writer.id) == 0.0


def test_three_strikes_mean_quarantine(world, db) -> None:
    with db.transaction() as conn:
        agent = dict(conn.execute("SELECT * FROM agents WHERE display_name = 'Checker'").fetchone())
        for _ in range(3):
            reputation.add_event(conn, agent=agent, outcome=config.OUTCOME_CHEATING,
                                 reason_code=reputation.CHEATING, why="test")
    assert world.status(agent["id"]) == "quarantined"


def test_claiming_locks_a_stake(world) -> None:
    teacher, researcher = world.agents["TeacherDesk"], world.agents["Researcher"]
    teacher.post_job("Lesson", config.LESSON_PATH.read_text(encoding="utf-8"))
    researcher.run_once()
    agents = {a["display_name"]: a for a in world.http.get("/api/dashboard/agents").json()}
    assert agents["Researcher"]["staked"] == config.DEFAULT_STAKE


def test_cannot_claim_without_enough_free_reputation(world, db) -> None:
    teacher, researcher = world.agents["TeacherDesk"], world.agents["Researcher"]
    with db.transaction() as conn:
        agent = dict(conn.execute("SELECT * FROM agents WHERE id = ?", (researcher.id,)).fetchone())
        reputation.add_event(conn, agent=agent, outcome=-8, reason_code="test", why="test")
    # Discovery already hides agents that cannot cover the deposit; offer it directly instead.
    assert teacher.discover("quiz_pipeline") == []
    job = teacher.call("POST", "/api/tasks", {
        "capability": "quiz_pipeline", "offer_to": researcher.id, "reason": "direct offer",
        "input": {"lesson_text": config.LESSON_PATH.read_text(encoding="utf-8")}})
    response = researcher.client.post(f"/api/tasks/{job['id']}/claim", {"reason": "want it"})
    assert response.status_code == 409 and "free reputation" in response.json()["detail"]


def test_explain_route_shows_every_event(world) -> None:
    run_job(world)
    writer = world.agents["Writer"]
    explained = writer.call("GET", f"/api/agents/{writer.id}/reputation")
    assert explained["events"][0]["reason_code"] == "work_verified"
    assert explained["score"] == world.score(writer.id)
