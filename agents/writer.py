"""Writer: stakes reputation, writes the quiz, then finds an independent checker."""

from __future__ import annotations

from typing import Any

import config
from agents.base import Agent


class Writer(Agent):
    role = "writer"
    capabilities = ["write_quiz"]
    permissions = ["discover", "post_task", "claim_task", "submit"]

    def make_quiz(self, task: dict[str, Any]) -> list[dict[str, Any]]:
        return self.llm.write_quiz(task["input"]["facts"], config.QUIZ_QUESTIONS)

    def run_once(self) -> bool:
        for task in self.inbox():
            if task["capability"] != "write_quiz":
                continue
            if task["status"] == "offered":
                claim = self.call("POST", f"/api/tasks/{task['id']}/claim",
                                  {"reason": "Quiz writing is my skill; staking reputation on it."})
                self.say(f"Claimed quiz task {task['id']} (staked {claim['staked']:g}).")
                result = self.call("POST", f"/api/tasks/{task['id']}/submit", {
                    "output": {"questions": self.make_quiz(task)},
                    "reason": f"{config.QUIZ_QUESTIONS} questions, each answer linked to a fact.",
                })
                self.say(f"Submitted quiz: {'passed' if result['ok'] else 'FAILED'} code check ({result['check']}).")
                if result["ok"]:
                    self.ask_for_check(task["id"])
                return True
        return False

    def ask_for_check(self, task_id: str) -> None:
        candidates = self.discover("check_quiz", target_task_id=task_id)
        if not candidates:
            self.say("No independent checker available yet.")
            return
        pick = candidates[0]
        self.say(f"Discovery picked checker {pick['display_name']} (different owner, rank {pick['rank']}).")
        self.call("POST", "/api/tasks", {
            "capability": "check_quiz", "offer_to": pick["agent_id"], "input": {"target_task_id": task_id},
            "reason": "Need an independent check before the quiz counts.",
        })
