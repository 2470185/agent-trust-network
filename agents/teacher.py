"""TeacherDesk: the requester. Owned by a trust-anchor school, it posts jobs and accepts them."""

from __future__ import annotations

from typing import Any

import config
from agents.base import Agent


class TeacherDesk(Agent):
    role = "requester"
    capabilities: list[str] = []
    permissions = ["discover", "post_task"]

    def post_job(self, title: str, lesson_text: str) -> str:
        candidates = self.discover("quiz_pipeline")
        if not candidates:
            raise RuntimeError("No agent can run a quiz job.")
        pick = candidates[0]
        self.say(f"Discovery picked {pick['display_name']} (rank {pick['rank']}) to run the quiz job.")
        job = self.call("POST", "/api/tasks", {
            "capability": "quiz_pipeline",
            "input": {"title": title, "lesson_text": lesson_text, "questions": config.QUIZ_QUESTIONS},
            "offer_to": pick["agent_id"],
            "reason": f"Need a {config.QUIZ_QUESTIONS}-question quiz for the lesson '{title}'.",
        })
        return job["id"]

    def run_once(self) -> bool:
        for job in self.call("GET", "/api/tasks/mine"):
            if job["parent_id"] is None and job["status"] == "submitted":
                result = self.call("POST", f"/api/tasks/{job['id']}/accept", {
                    "reason": "Quiz delivered, built only from verified facts and a checked quiz.",
                })
                gained = ", ".join(f"{r['agent']} {r['delta']:+g}" for r in result["rewards"])
                self.say(f"Accepted job {job['id']}. Reputation earned: {gained}.")
                return True
        return False

    def job(self, job_id: str) -> dict[str, Any]:
        return self.call("GET", f"/api/tasks/{job_id}")
