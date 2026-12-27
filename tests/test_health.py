"""Smoke tests: the server starts and the lesson file is in place."""

import config


def test_health_ok(http) -> None:
    response = http.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_lesson_file_exists() -> None:
    text = config.LESSON_PATH.read_text(encoding="utf-8")
    assert "evaporation" in text.lower()
