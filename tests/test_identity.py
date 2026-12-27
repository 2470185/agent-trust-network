"""The front door: signatures, timestamps, nonces, permissions, registration rules."""

from __future__ import annotations

import time
from types import SimpleNamespace

from agents.world import registration_request
from agentsdk.client import SignedClient
from agentsdk.keys import KeyPair
from agentsdk.signing import HEADER_SIGNATURE, HEADER_TIMESTAMP


def test_valid_signed_request_passes(world) -> None:
    assert world.agents["Researcher"].client.get("/api/tasks/inbox").status_code == 200


def test_unsigned_request_is_refused(world, http) -> None:
    assert http.get("/api/tasks/inbox").status_code == 401


def test_unknown_agent_is_refused(world, http) -> None:
    stranger = SignedClient(http, KeyPair.generate())
    assert stranger.get("/api/tasks/inbox").status_code == 401


def test_wrong_key_for_claimed_id_is_refused(world, http) -> None:
    researcher = world.agents["Researcher"]
    forger = SignedClient(http, KeyPair.generate(), agent_id=researcher.id)
    response = forger.get("/api/tasks/inbox")
    assert response.status_code == 401
    assert "forged or tampered" in response.json()["detail"]


def test_tampered_body_is_refused(world, http) -> None:
    client = world.agents["TeacherDesk"].client
    request = client.build("POST", "/api/tasks", {"capability": "x", "input": {"lesson_text": "a"}, "reason": "ok!"})
    request.body = request.body.replace(b'"x"', b'"y"')  # change one byte after signing
    assert client.send(request).status_code == 401


def test_old_timestamp_is_refused(world) -> None:
    client = world.agents["Researcher"].client
    request = client.build("GET", "/api/tasks/inbox")
    request.headers[HEADER_TIMESTAMP] = str(int(time.time()) - 3600)  # signature no longer matches either
    assert client.send(request).status_code == 401


def test_stale_but_correctly_signed_request_is_refused(world, monkeypatch) -> None:
    client = world.agents["Researcher"].client
    monkeypatch.setattr(time, "time", lambda: 1_000_000.0)  # sign as if long ago
    request = client.build("GET", "/api/tasks/inbox")
    monkeypatch.undo()
    response = client.send(request)
    assert response.status_code == 401 and "timestamp" in response.json()["detail"]


def test_replay_is_refused(world, http) -> None:
    client = world.agents["Researcher"].client
    request = client.build("GET", "/api/tasks/inbox")
    assert client.send(request).status_code == 200
    replay = http.request(request.method, request.path, content=request.body, headers=request.headers)
    assert replay.status_code == 409


def test_missing_permission_is_refused(world) -> None:
    checker = world.agents["Checker"]  # has no post_task permission
    response = checker.client.post("/api/tasks", {"capability": "x", "input": {"lesson_text": "a"},
                                                  "reason": "trying"})
    assert response.status_code == 403


def test_every_refusal_is_logged(world, http) -> None:
    http.get("/api/tasks/inbox")
    rows = http.get("/api/dashboard/audit").json()
    assert rows[0]["result"] == "refused" and rows[0]["status_code"] == 401


def test_registration_with_someone_elses_public_key_is_refused(world, http) -> None:
    researcher = world.agents["Researcher"]
    fake = SimpleNamespace(public_key_hex=researcher.keys.public_key_hex,
                           signing_key=KeyPair.generate().signing_key, agent_id=researcher.id)
    response = registration_request(world.owners["Lab B"], fake, "Copycat", ["write_quiz"], ["submit"], http)
    assert response.status_code == 401


def test_lookalike_name_is_refused(world, http) -> None:
    response = registration_request(world.owners["Lab B"], KeyPair.generate(), "R\u0435searcher",
                                    ["write_quiz"], ["submit"], http)
    assert response.status_code == 409


def test_owner_agent_limit(world, http) -> None:
    owner = world.owners["Lab B"]  # already owns Checker
    codes = [registration_request(owner, KeyPair.generate(), f"Helper {n}", ["write_quiz"], ["submit"], http)
             .status_code for n in range(3)]
    assert codes == [201, 201, 429]


def test_profile_not_signed_by_owner_is_refused(world, http) -> None:
    keys = KeyPair.generate()
    imposter_owner = SimpleNamespace(id=world.owners["Lab A"].id, keys=KeyPair.generate())
    response = registration_request(imposter_owner, keys, "Sneaky", ["write_quiz"], ["submit"], http)
    assert response.status_code == 401


def test_signature_header_must_be_hex(world) -> None:
    client = world.agents["Researcher"].client
    request = client.build("GET", "/api/tasks/inbox")
    request.headers[HEADER_SIGNATURE] = "not-hex"
    assert client.send(request).status_code == 401
