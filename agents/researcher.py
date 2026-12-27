"""Researcher: runs a quiz job. Extracts facts itself, then finds a writer through discovery."""

from __future__ import annotations

from typing import Any

import config
from agents.base import Agent, AgentError


class Researcher(Agent):
    role = "researcher"
    capabilities = ["quiz_pipeline", "extract_facts"]
    permissions = ["discover", "post_task", "claim_task", "submit"]

    def __init__(self, *args: Any, **kwargs: Any):
        super().__init__(*args, **kwargs)
        self.use_newcomer_slot_next = False  # policy: sometimes give a new agent a chance

    def run_once(self) -> bool:
        for task in self.inbox():
            if task["capability"] == "quiz_pipeline" and task["status"] == "offered":
                self.call("POST", f"/api/tasks/{task['id']}/claim",
                          {"reason": "Quiz jobs match my skills; I will coordinate it."})
                self.say(f"Claimed job {task['id']}.")
                return True
            if task["capability"] == "quiz_pipeline" and task["status"] == "claimed":
                if self._advance(task):
                    return True
        return False

    def _children(self, job: dict[str, Any], capability: str) -> list[dict[str, Any]]:
        return [c for c in job["children"] if c["capability"] == capability]

    def _advance(self, job: dict[str, Any]) -> bool:
        facts_tasks = [c for c in self._children(job, "extract_facts") if c["status"] == "verified"]
        if not facts_tasks:
            return self._extract_facts(job)
        quiz_tasks = self._children(job, "write_quiz")
        done = [q for q in quiz_tasks if q["status"] == "verified"]
        if done:
            self.call("POST", f"/api/tasks/{job['id']}/submit", {
                "output": {"quiz_task_id": done[0]["id"], "facts_task_id": facts_tasks[0]["id"]},
                "reason": "Facts verified and quiz checked; delivering the finished quiz.",
            })
            self.say(f"Delivered job {job['id']} to the requester.")
            return True
        if any(q["status"] in ("offered", "claimed", "submitted") for q in quiz_tasks):
            return False  # a writer is on it
        failed_writers = ",".join(q["assignee_id"] for q in quiz_tasks if q["status"] == "failed" and q["assignee_id"])
        newcomer = self.use_newcomer_slot_next
        candidates = self.discover("write_quiz", newcomer="true" if newcomer else "", exclude=failed_writers)
        if newcomer:
            self.use_newcomer_slot_next = False
        if not candidates:
            return False
        pick = candidates[0]
        slot = "newcomer slot" if newcomer else f"rank {pick['rank']}"
        why = "after a failed attempt, " if failed_writers else ""
        self.say(f"Discovery picked writer {pick['display_name']} ({why}{slot}).")
        facts = self.call("GET", f"/api/tasks/{facts_tasks[0]['id']}")["submission"]["output"]["facts"]
        self.call("POST", "/api/tasks", {
            "capability": "write_quiz", "parent_id": job["id"], "offer_to": pick["agent_id"],
            "input": {"facts": facts, "questions": config.QUIZ_QUESTIONS},
            "reason": f"Need {config.QUIZ_QUESTIONS} questions built from my verified facts.",
        })
        return True

    def _extract_facts(self, job: dict[str, Any]) -> bool:
        step = self.call("POST", "/api/tasks", {
            "capability": "extract_facts", "parent_id": job["id"], "offer_to": self.id,
            "input": {}, "reason": "I extract the facts myself; the server will check every quote.",
        })
        self.call("POST", f"/api/tasks/{step['id']}/claim", {"reason": "My own step of the job."})
        lesson = job["input"]["lesson_text"]
        facts = self.llm.extract_facts(lesson, config.QUIZ_QUESTIONS)
        try:
            result = self.call("POST", f"/api/tasks/{step['id']}/submit", {
                "output": {"facts": facts}, "reason": f"{len(facts)} facts, each with an exact quote.",
            })
        except AgentError as exc:
            self.say(f"Facts refused: {exc}")
            return True
        self.say(f"Facts submitted: {result['check']}")
        return True
