"""Every test gets its own fresh network in a temporary database."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from agents.world import World, build_world
from network.main import create_app

ADMIN = "test-admin-token"


@pytest.fixture()
def app(tmp_path):
    return create_app(tmp_path / "test.db", admin_token=ADMIN)


@pytest.fixture()
def http(app):
    with TestClient(app) as client:
        yield client


@pytest.fixture()
def world(http) -> World:
    """Fresh network: Sunrise School (trust anchor), Lab A, Lab B and the 4 demo agents."""
    return build_world(http, ADMIN, verbose=False)


@pytest.fixture()
def db(app):
    return app.state.db
