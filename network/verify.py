"""Code checks run by the server before any opinion counts.

The lesson text travels inside the task, so the server can check every claim against it.
A made-up quote is simply not in the text: no reviewer can approve it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

import config


@dataclass
class CheckResult:
    ok: bool
    detail: str


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", str(text)).strip().casefold()


def check_facts(task_input: dict[str, Any], output: dict[str, Any]) -> CheckResult:
    """Researcher's work: every fact carries an exact quote that exists in the lesson."""
    lesson = _norm(task_input.get("lesson_text", ""))
    facts = output.get("facts")
    if not isinstance(facts, list) or len(facts) < config.QUIZ_QUESTIONS:
        return CheckResult(False, f"Need at least {config.QUIZ_QUESTIONS} facts.")
    seen: set[str] = set()
    for fact in facts:
        if not isinstance(fact, dict):
            return CheckResult(False, "Each fact must be an object.")
        fid, quote, term = fact.get("id"), fact.get("quote", ""), fact.get("term", "")
        if not fid or fid in seen:
            return CheckResult(False, f"Missing or repeated fact id: {fid!r}.")
        seen.add(fid)
        if len(_norm(quote)) < 15 or _norm(quote) not in lesson:
            return CheckResult(False, f"Fact {fid}: quote is not in the lesson.")
        if not term or _norm(term) not in _norm(quote):
            return CheckResult(False, f"Fact {fid}: key term is not inside its own quote.")
    return CheckResult(True, f"{len(facts)} facts, every quote found in the lesson.")


def check_quiz(task_input: dict[str, Any], output: dict[str, Any]) -> CheckResult:
    """Writer's work: N questions, each answer found inside the quote of the fact it cites."""
    lesson = _norm(task_input.get("lesson_text", ""))
    facts = {f["id"]: f for f in task_input.get("facts", []) if isinstance(f, dict) and "id" in f}
    questions = output.get("questions")
    if not isinstance(questions, list) or len(questions) != config.QUIZ_QUESTIONS:
        return CheckResult(False, f"Need exactly {config.QUIZ_QUESTIONS} questions.")
    for i, q in enumerate(questions, start=1):
        if not isinstance(q, dict):
            return CheckResult(False, f"Question {i} must be an object.")
        fact = facts.get(q.get("fact_id"))
        text, answer = _norm(q.get("question", "")), _norm(q.get("answer", ""))
        if fact is None:
            return CheckResult(False, f"Question {i} cites a fact that was never given.")
        if not text or not answer:
            return CheckResult(False, f"Question {i} is empty.")
        quote = _norm(fact.get("quote", ""))
        if quote not in lesson:
            return CheckResult(False, f"Question {i}: cited quote is not in the lesson.")
        if answer not in quote:
            return CheckResult(False, f"Question {i}: answer '{q.get('answer')}' is not in its quote.")
        if answer in text:
            return CheckResult(False, f"Question {i} gives away its own answer.")
        options = q.get("options")
        if options is not None and answer not in [_norm(o) for o in options]:
            return CheckResult(False, f"Question {i}: the answer is not one of the options.")
    return CheckResult(True, f"{len(questions)} questions, every answer backed by a lesson quote.")


CHECKS = {"extract_facts": check_facts, "write_quiz": check_quiz}


def run_check(capability: str, task_input: dict[str, Any], output: dict[str, Any]) -> CheckResult:
    check = CHECKS.get(capability)
    if check is None:
        return CheckResult(True, "No code check for this skill.")
    try:
        return check(task_input, output)
    except (TypeError, AttributeError, KeyError) as exc:
        return CheckResult(False, f"Malformed output: {exc}")
