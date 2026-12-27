"""Checker: re-runs the code checks and reads the quiz, then signs a review."""

from __future__ import annotations

from agents.base import Agent
from network.verify import check_quiz


class Checker(Agent):
    role = "checker"
    capabilities = ["check_quiz"]
    permissions = ["discover", "claim_task", "review"]

    def run_once(self) -> bool:
        for task in self.inbox():
            if task["capability"] != "check_quiz" or task["status"] != "offered":
                continue
            self.call("POST", f"/api/tasks/{task['id']}/claim",
                      {"reason": "Checking quizzes is my skill; I am independent of the author."})
            target = self.call("GET", f"/api/tasks/{task['input']['target_task_id']}")
            quiz = target["submission"]["output"]
            result = check_quiz(target["input"], quiz)
            note = self.llm.review_note(quiz.get("questions", []))
            verdict = "approve" if result.ok else "reject"
            self.call("POST", f"/api/tasks/{target['id']}/review",
                      {"verdict": verdict, "reason": f"{result.detail} {note}"})
            self.say(f"Reviewed quiz {target['id']}: {verdict}.")
            return True
        return False
