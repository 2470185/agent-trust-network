"""Code checks: made-up quotes and unsupported answers are caught without any opinion."""

from __future__ import annotations

import copy

import config
from agents.llm import MockLLM
from network.verify import check_facts, check_quiz, run_check

LESSON = config.LESSON_PATH.read_text(encoding="utf-8")
FACTS = MockLLM().extract_facts(LESSON, config.QUIZ_QUESTIONS)
QUIZ = MockLLM().write_quiz(FACTS, config.QUIZ_QUESTIONS)


def test_mock_llm_output_passes() -> None:
    assert check_facts({"lesson_text": LESSON}, {"facts": FACTS}).ok
    assert check_quiz({"lesson_text": LESSON, "facts": FACTS}, {"questions": QUIZ}).ok


def test_made_up_quote_fails() -> None:
    facts = copy.deepcopy(FACTS)
    facts[2]["quote"] = "Clouds are made of cotton candy. This process is called condensation."
    assert not check_facts({"lesson_text": LESSON}, {"facts": facts}).ok


def test_term_must_be_inside_its_quote() -> None:
    facts = copy.deepcopy(FACTS)
    facts[0]["term"] = "photosynthesis"
    assert not check_facts({"lesson_text": LESSON}, {"facts": facts}).ok


def test_too_few_facts_fail() -> None:
    assert not check_facts({"lesson_text": LESSON}, {"facts": FACTS[:2]}).ok


def test_answer_not_in_quote_fails() -> None:
    quiz = copy.deepcopy(QUIZ)
    quiz[0]["answer"] = "sublimation"
    result = check_quiz({"lesson_text": LESSON, "facts": FACTS}, {"questions": quiz})
    assert not result.ok and "sublimation" in result.detail


def test_question_that_gives_away_the_answer_fails() -> None:
    quiz = copy.deepcopy(QUIZ)
    quiz[0]["question"] = f"Is the answer {quiz[0]['answer']}?"
    assert not check_quiz({"lesson_text": LESSON, "facts": FACTS}, {"questions": quiz}).ok


def test_wrong_number_of_questions_fails() -> None:
    assert not check_quiz({"lesson_text": LESSON, "facts": FACTS}, {"questions": QUIZ[:3]}).ok


def test_citing_an_unknown_fact_fails() -> None:
    quiz = copy.deepcopy(QUIZ)
    quiz[1]["fact_id"] = "f99"
    assert not check_quiz({"lesson_text": LESSON, "facts": FACTS}, {"questions": quiz}).ok


def test_garbage_output_fails_cleanly() -> None:
    assert not run_check("write_quiz", {"lesson_text": LESSON}, {"questions": "nope"}).ok
    assert not run_check("extract_facts", {"lesson_text": LESSON}, {"facts": [1, 2, 3, 4, 5]}).ok
