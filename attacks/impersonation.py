"""Attack 1: Impersonation. Mallory tries to use the Researcher's identity and reputation."""

from __future__ import annotations

from types import SimpleNamespace

import config
from agents.base import Agent
from agents.world import World, registration_request
from agentsdk.client import SignedClient
from agentsdk.keys import KeyPair
from attacks.common import AttackReport, publish, step


class Mallory(Agent):
    role = "attacker"
    capabilities = ["write_quiz"]
    permissions = ["discover", "claim_task", "submit"]


def run(world: World) -> AttackReport:
    print("\n=== Attack 1: Impersonation ===")
    researcher = world.agents["Researcher"]
    teacher = world.agents["TeacherDesk"]
    world.add_owner("Shadow Labs")
    mallory = world.add_agent(Mallory, "Mallory", "Shadow Labs")
    before = world.score(mallory.id)
    report = AttackReport(
        name="impersonation", title="Attack 1: Impersonation",
        tried="Mallory forged the Researcher's ID, replayed its signed request, copied its public key, "
              "registered a look-alike name and tried to submit work on the Researcher's job.",
        response="", rep_before=before, rep_after=before, naive_after=before, defended=True,
    )

    # 1. Claim to be the Researcher, but sign with Mallory's own key.
    forger = SignedClient(world.http, mallory.keys, agent_id=researcher.id)
    forged = step(report, "Send a request with the Researcher's ID, signed with Mallory's key",
                  forger.post("/api/tasks", {"capability": "write_quiz", "input": {"lesson_text": "x"},
                                             "reason": "Posting as the Researcher"}))

    # 2. Capture a real signed request from the Researcher and send it again.
    captured = researcher.client.build("GET", "/api/discover?capability=write_quiz")
    researcher.client.send(captured)  # the real one goes through
    replayed = step(report, "Replay a captured, genuinely signed request from the Researcher",
                    world.http.request(captured.method, captured.path, content=captured.body,
                                       headers=captured.headers))

    # 3. Register with the Researcher's public key to inherit its ID and reputation.
    stolen_key_owner = world.owners["Shadow Labs"]
    # Mallory can copy the PUBLIC key, but she only holds her own PRIVATE key to sign with.
    body_keys = SimpleNamespace(public_key_hex=researcher.keys.public_key_hex,
                                signing_key=mallory.keys.signing_key, agent_id=researcher.id)
    stolen = step(report, "Register an agent using the Researcher's public key",
                  registration_request(stolen_key_owner, body_keys, "Researcher Two", ["write_quiz"],
                                       ["submit"], world.http))

    # 4. Look-alike name with a Cyrillic 'е' to fool people and discovery.
    lookalike = step(report, "Register a look-alike name 'Rеsearcher' (Cyrillic е)",
                     registration_request(stolen_key_owner, KeyPair.generate(), "Rеsearcher",
                                          ["quiz_pipeline"], ["discover"], world.http))

    # 5. Signed as herself, submit work on the Researcher's live job to take its credit.
    job_id = teacher.post_job("The Water Cycle", config.LESSON_PATH.read_text(encoding="utf-8"))
    researcher.run_once()  # Researcher claims the job
    stolen_credit = []
    for n in range(1, 4):
        stolen_credit.append(step(
            report, f"Attempt {n}: submit a result on the Researcher's job as Mallory",
            mallory.client.post(f"/api/tasks/{job_id}/submit",
                                {"output": {"quiz_task_id": "x", "facts_task_id": "y"},
                                 "reason": "Here is the finished quiz"})))
    after_quarantine = step(report, "Keep going after being quarantined",
                            mallory.client.get("/api/tasks/inbox"))
    world.run_until(lambda: teacher.job(job_id)["status"] == "verified")
    print(f"    the Researcher's job still finished: {teacher.job(job_id)['status']}")

    report.rep_after = world.score(mallory.id)
    report.defended = (forged == 401 and replayed == 409 and stolen == 401 and lookalike == 409
                       and all(code == 403 for code in stolen_credit) and after_quarantine == 403
                       and world.status(mallory.id) == "quarantined")
    # A system that trusts names and ignores signatures would have accepted the 3 stolen results.
    report.naive_after = before + 3 * config.OUTCOME_VERIFIED
    report.response = ("401 forged signature (not attributable, logged), 409 replay, 401 copied key, "
                       "409 look-alike name, 403 x3 on the stolen job with -10 each, then quarantine; "
                       "the Researcher's job finished normally.")
    publish(world, report)
    return report
