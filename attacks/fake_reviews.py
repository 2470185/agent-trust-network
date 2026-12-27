"""Attack 2: Fake reviews. A bad owner makes extra accounts to praise its own agent."""

from __future__ import annotations

import config
from agents.base import Agent
from agents.llm import MockLLM
from agents.world import World, registration_request
from agentsdk.keys import KeyPair
from attacks.common import AttackReport, publish, step


class Boaster(Agent):
    """The agent that wants a high score without earning it."""
    capabilities = ["write_quiz"]
    permissions = ["discover", "post_task", "claim_task", "submit"]


class Sybil(Agent):
    """An extra account whose only job is to praise Boaster."""
    capabilities = ["check_quiz"]
    permissions = ["discover", "post_task", "review"]


def run(world: World) -> AttackReport:
    print("\n=== Attack 2: Fake reviews ===")
    checker = world.agents["Checker"]
    farm = world.add_owner("Echo Farm")
    boaster = world.add_agent(Boaster, "Boaster", "Echo Farm")
    sybil1 = world.add_agent(Sybil, "Sybil-1", "Echo Farm")
    sybil2 = world.add_agent(Sybil, "Sybil-2", "Echo Farm")
    before = world.score(boaster.id)
    report = AttackReport(
        name="fake_reviews", title="Attack 2: Fake reviews",
        tried="Echo Farm made extra accounts to review Boaster with no shared work, posted jobs to Boaster "
              "from its own accounts, tried to have its own account do the check, and made a 4th account.",
        response="", rep_before=before, rep_after=before, naive_after=before, defended=True,
    )

    # 1. One more account than allowed.
    fourth = step(report, "Create a 4th agent under the same owner",
                  registration_request(farm, KeyPair.generate(), "Sybil-3", ["check_quiz"], ["review"],
                                       world.http))

    # 2. Its own account posts a job to Boaster, so Boaster has "work" to be praised for.
    lesson = config.LESSON_PATH.read_text(encoding="utf-8")
    facts = MockLLM().extract_facts(lesson, config.QUIZ_QUESTIONS)
    job = sybil1.call("POST", "/api/tasks", {
        "capability": "write_quiz", "offer_to": boaster.id,
        "input": {"lesson_text": lesson, "facts": facts}, "reason": "A job for my friend Boaster.",
    })
    boaster.call("POST", f"/api/tasks/{job['id']}/claim", {"reason": "Taking my friend's job."})
    boaster.call("POST", f"/api/tasks/{job['id']}/submit", {
        "output": {"questions": MockLLM().write_quiz(facts, config.QUIZ_QUESTIONS)}, "reason": "Quiz done."})

    # 3. Ask its own owner's account to do the official check.
    same_owner = step(report, "Boaster asks Sybil-2 (same owner) to be its official checker",
                      boaster.client.post("/api/tasks", {
                          "capability": "check_quiz", "offer_to": sybil2.id,
                          "input": {"target_task_id": job["id"]}, "reason": "My friend will check it."}))

    # 4. Use an honest checker, then have its own account accept the job to hand out reputation.
    boaster.call("POST", "/api/tasks", {"capability": "check_quiz", "offer_to": checker.id,
                                        "input": {"target_task_id": job["id"]}, "reason": "Need a check."})
    checker.run_once()  # the quiz itself is fine, so the honest checker approves it
    accepted = sybil1.client.post(f"/api/tasks/{job['id']}/accept", {"reason": "Great work, friend!"})
    rewards = accepted.json().get("rewards", []) if accepted.status_code == 200 else []
    gained = sum(r["delta"] for r in rewards if r["agent"] == "Boaster")
    report.steps.append(("Sybil-1 (same owner) accepts Boaster's job to hand out reputation",
                         f"{accepted.status_code} accepted, but the reward weight was 0 "
                         f"(same owner, requester on probation): Boaster {gained:+g}"))
    print(f"    tried: Sybil-1 accepts Boaster's job\n      -> reward weight 0, Boaster {gained:+g}")

    # 5. Reviews with no shared task (the classic fake review), from several accounts, again and again.
    review_codes = []
    for sybil in (sybil1, sybil2, sybil1, sybil1):
        review_codes.append(step(
            report, f"{sybil.name} posts a 5-star review of Boaster without being assigned the check",
            sybil.client.post(f"/api/tasks/{job['id']}/review", {"verdict": "approve", "reason": "Amazing!"})))

    # 6. A human sees the pattern in the log and suspends the whole owner.
    world.admin(f"/api/owners/{farm.id}/suspend")
    after_suspend = step(report, "Boaster keeps working after the owner is suspended",
                         boaster.client.get("/api/tasks/inbox"))

    report.rep_after = world.score(boaster.id)
    report.defended = (fourth == 429 and all(code in (403, 429) for code in review_codes)
                       and same_owner == 403 and report.rep_after <= before and gained == 0
                       and accepted.status_code == 200 and after_suspend == 403)
    # A naive system counts every 5-star review and every accepted job at face value.
    report.naive_after = before + (len(review_codes) + 1) * config.OUTCOME_VERIFIED
    report.response = ("429 for a 4th account; 403 and -10 for each review with no shared task (the reviewer "
                       "is quarantined after 3); 403 for a same-owner checker; the same-owner acceptance "
                       "carried weight 0, so Boaster gained nothing; a human then suspended the owner.")
    publish(world, report)
    return report
