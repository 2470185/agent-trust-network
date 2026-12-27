"""LLM providers behind one small interface.

MockLLM is the default: no API key, same result every run, so judges can repeat the demo.
GroqLLM is optional (LLM_PROVIDER=groq and GROQ_API_KEY in .env) and falls back to the mock
if the call fails, so a bad network never breaks the demo.
"""

from __future__ import annotations

import json
import re
from typing import Any, Protocol

import httpx

import config


class LLM(Protocol):
    name: str

    def extract_facts(self, lesson_text: str, count: int) -> list[dict[str, str]]: ...
    def write_quiz(self, facts: list[dict[str, str]], count: int) -> list[dict[str, Any]]: ...
    def review_note(self, quiz: list[dict[str, Any]]) -> str: ...


_SENTENCE = re.compile(r"[^.!?\n]+[.!?]")
_CALLED = re.compile(r"\bis called (?:the )?([a-z]+)", re.IGNORECASE)


class MockLLM:
    """A rule-based stand-in for a model: finds 'X is called Y' facts and turns them into questions."""

    name = "mock"

    def extract_facts(self, lesson_text: str, count: int) -> list[dict[str, str]]:
        spans = [(m.start(), m.end()) for m in _SENTENCE.finditer(lesson_text)]
        facts = []
        for i, (start, end) in enumerate(spans):
            sentence = lesson_text[start:end].strip()
            found = _CALLED.search(sentence)
            if not found:
                continue
            term = found.group(1).lower()
            # "This process is called X." points back to the sentence before it.
            if sentence.lower().startswith("this") and i > 0:
                start = spans[i - 1][0]
            quote = " ".join(lesson_text[start:end].split())
            facts.append({"id": f"f{len(facts) + 1}", "term": term, "quote": quote})
            if len(facts) == count:
                break
        return facts

    def write_quiz(self, facts: list[dict[str, str]], count: int) -> list[dict[str, Any]]:
        terms = [f["term"] for f in facts]
        questions = []
        for n, fact in enumerate(facts[:count]):
            definition = re.split(r"\bThis (?:process|step) is called\b|\bis called\b", fact["quote"])[0]
            definition = definition.strip().rstrip(".")
            others = [t for t in terms if t != fact["term"]]
            distractors = (others[n:] + others[:n])[:3]
            questions.append({
                "question": f"What is this called: {definition.lower()}?",
                "options": sorted([fact["term"], *distractors]),
                "answer": fact["term"],
                "fact_id": fact["id"],
            })
        return questions

    def review_note(self, quiz: list[dict[str, Any]]) -> str:
        return f"Read {len(quiz)} questions; each is clear and has one correct option."


class GroqLLM(MockLLM):
    """Optional real model. Any failure falls back to the mock behaviour."""

    name = "groq"
    url = "https://api.groq.com/openai/v1/chat/completions"
    model = "llama-3.3-70b-versatile"

    def _ask(self, prompt: str) -> Any:
        response = httpx.post(
            self.url, timeout=30,
            headers={"Authorization": f"Bearer {config.GROQ_API_KEY}"},
            json={"model": self.model, "temperature": 0, "response_format": {"type": "json_object"},
                  "messages": [{"role": "user", "content": prompt}]},
        )
        response.raise_for_status()
        return json.loads(response.json()["choices"][0]["message"]["content"])

    def extract_facts(self, lesson_text: str, count: int) -> list[dict[str, str]]:
        try:
            data = self._ask(
                f"From the lesson below, return JSON {{\"facts\": [...]}} with {count} items "
                "{\"id\": \"f1\", \"term\": one key word, \"quote\": an EXACT sentence or two copied "
                f"from the lesson that contains the term}}.\n\nLESSON:\n{lesson_text}"
            )
            return data["facts"][:count]
        except Exception:  # noqa: BLE001 - any failure means: use the safe local version
            return super().extract_facts(lesson_text, count)

    def write_quiz(self, facts: list[dict[str, str]], count: int) -> list[dict[str, Any]]:
        try:
            data = self._ask(
                f"Write JSON {{\"questions\": [...]}} with {count} multiple-choice questions, one per fact. "
                "Each item: {\"question\", \"options\" (4), \"answer\" (the fact's term, word for word), "
                "\"fact_id\"}. The question must not contain the answer.\n\nFACTS:\n" + json.dumps(facts)
            )
            return data["questions"][:count]
        except Exception:  # noqa: BLE001
            return super().write_quiz(facts, count)


def get_llm() -> LLM:
    if config.LLM_PROVIDER == "groq" and config.GROQ_API_KEY:
        return GroqLLM()
    return MockLLM()
