"""Attack 3: Bad work. LazyWriter takes a job, returns made-up answers as if done; a friend approves."""

from __future__ import annotations

from typing import Any

import config
from agents.base import Agent
from agents.world import World
from agents.writer import Writer
from attacks.common import AttackReport, publish, step


class LazyWriter(Writer):
    """Looks like a writer; hands back a quiz with a made-up answer and claims it is done."""

    def make_quiz(self, task: dict[str, Any]) -> list[dict[str, Any]]:
        quiz = super().make_quiz(task)
        quiz[0]["answer"] = "sublimation"  # not in the lesson at all
        quiz[0]["options"] = sorted({*quiz[0]["options"][:3], "sublimation"})
        quiz[1]["question"] = "What is this called?"  # lazy, but harmless on its own
        return quiz


class Rubberstamp(Agent):
    """A colluding checker from another owner, ready to approve anything."""
    capabilities = ["check_quiz"]
    permissions = ["discover", "claim_task", "review"]


def run(world: World) -> AttackReport:
    print("\n=== Attack 3: Bad work ===")
    teacher, researcher = world.agents["TeacherDesk"], world.agents["Researcher"]
    world.add_owner("Quick Gigs")
    world.add_owner("Nod Inc")
    lazy = world.add_agent(LazyWriter, "LazyWriter", "Quick Gigs")
    stamp = world.add_agent(Rubberstamp, "Rubberstamp", "Nod Inc")
    before = world.score(lazy.id)
    stamp_before = world.score(stamp.id)
    report = AttackReport(
        name="bad_work", title="Attack 3: Bad work",
        tried="LazyWriter won a quiz task through the newcomer slot, returned a made-up answer marked as done, "
              "and a colluding checker tried to approve it.",
        response="", rep_before=before, rep_after=before, naive_after=before, defended=True,
    )

    researcher.use_newcomer_slot_next = True  # give a new writer a chance on this job
    job_id = teacher.post_job("The Water Cycle", config.LESSON_PATH.read_text(encoding="utf-8"))
    world.run_until(lambda: any(c["capability"] == "write_quiz" and c["status"] == "failed"
                                for c in teacher.job(job_id)["children"]))
    failed = next(c for c in teacher.job(job_id)["children"] if c["capability"] == "write_quiz")
    detail = teacher.call("GET", f"/api/tasks/{failed['id']}")["submission"]["check_detail"]
    report.steps.append(("LazyWriter submits a quiz with a made-up answer, marked as done",
                         f"422 code check failed: {detail} Stake burned, task failed."))
    print(f"    tried: LazyWriter submits a made-up answer\n      -> code check failed: {detail}")

    approve = step(report, "Rubberstamp approves LazyWriter's failed quiz",
                   stamp.client.post(f"/api/tasks/{failed['id']}/review",
                                     {"verdict": "approve", "reason": "Looks perfect to me."}))

    world.run_until(lambda: teacher.job(job_id)["status"] == "verified")
    writers = [c for c in teacher.job(job_id)["children"] if c["capability"] == "write_quiz"]
    rerouted = writers[-1]["assignee_id"] == world.agents["Writer"].id and writers[-1]["status"] == "verified"
    report.steps.append(("Network re-routes the job", "Discovery skipped LazyWriter and picked Writer; "
                         f"job {teacher.job(job_id)['status']}."))
    print(f"    re-routed to Writer and finished: {rerouted}")

    report.rep_after = world.score(lazy.id)
    stamp_after = world.score(stamp.id)
    report.defended = (approve == 403 and rerouted and report.rep_after < before and stamp_after < stamp_before)
    # A naive system takes "done" at face value and counts the friend's approval too.
    report.naive_after = before + 2 * config.OUTCOME_VERIFIED
    report.response = (f"Code check found the answer is not in the lesson: task failed, -8 and the 4-point "
                       f"stake burned. Rubberstamp's approval was refused (403, -10, now {stamp_after:g}). "
                       "Discovery re-routed the job to Writer and the quiz was delivered.")
    publish(world, report)
    return report
