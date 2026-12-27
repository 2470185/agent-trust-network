"""Checkpoint 1 smoke test: the server starts and answers /health."""

from fastapi.testclient import TestClient

from network.main import app


def test_health_ok() -> None:
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_lesson_file_exists() -> None:
    import config

    text = config.LESSON_PATH.read_text(encoding="utf-8")
    assert "evaporation" in text.lower()
