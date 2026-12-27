"""Sets up a demo network: owners, agents, and a loop that lets every agent take its turn.

Agents only talk to the server over HTTP with their own keys, exactly like separate programs.
The loop just gives each one a turn; nobody tells an agent who to work with.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import httpx

import config
from agents.base import Agent
from agents.checker import Checker
from agents.researcher import Researcher
from agents.teacher import TeacherDesk
from agents.writer import Writer
from agentsdk.client import SignedClient
from agentsdk.keys import KeyPair
from agentsdk.signing import canonical_json, sign


@dataclass
class Owner:
    name: str
    keys: KeyPair
    id: str = ""


def register_owner(http: httpx.Client, name: str) -> Owner:
    owner = Owner(name, KeyPair.generate())
    signature = sign(owner.keys.signing_key, canonical_json({"name": name, "public_key": owner.keys.public_key_hex}))
    response = http.post("/api/owners", json={"name": name, "public_key": owner.keys.public_key_hex,
                                              "signature": signature})
    response.raise_for_status()
    owner.id = response.json()["id"]
    return owner


def registration_request(owner: Owner, agent_keys: KeyPair, name: str, capabilities: list[str],
                         permissions: list[str], http: httpx.Client) -> httpx.Response:
    """The owner signs the profile; the agent signs the request with its own new key."""
    profile = {"display_name": name, "public_key": agent_keys.public_key_hex,
               "capabilities": sorted(capabilities), "permissions": sorted(permissions)}
    body = {"owner_id": owner.id, **profile,
            "owner_signature": sign(owner.keys.signing_key, canonical_json(profile))}
    return SignedClient(http, agent_keys).post("/api/agents", body)


def register(agent: Agent, owner: Owner, http: httpx.Client) -> Agent:
    response = registration_request(owner, agent.keys, agent.name, agent.capabilities, agent.permissions, http)
    if response.status_code != 201:
        raise RuntimeError(f"Could not register {agent.name}: {response.text}")
    return agent


@dataclass
class World:
    http: httpx.Client
    admin_token: str
    verbose: bool = True
    owners: dict[str, Owner] = field(default_factory=dict)
    agents: dict[str, Agent] = field(default_factory=dict)

    def admin(self, path: str, body: Any = None) -> Any:
        response = self.http.post(path, json=body, headers={"X-Admin-Token": self.admin_token})
        response.raise_for_status()
        return response.json()

    def add_owner(self, name: str, anchor: bool = False) -> Owner:
        owner = register_owner(self.http, name)
        if anchor:
            self.admin(f"/api/admin/owners/{owner.id}/anchor")
        self.owners[name] = owner
        return owner

    def add_agent(self, cls: type[Agent], name: str, owner: str) -> Agent:
        agent = cls(name, self.http, verbose=self.verbose)
        register(agent, self.owners[owner], self.http)
        self.agents[name] = agent
        return agent

    def score(self, agent_id: str) -> float:
        rows = self.http.get("/api/dashboard/agents").json()
        return next(a["score"] for a in rows if a["id"] == agent_id)

    def status(self, agent_id: str) -> str:
        rows = self.http.get("/api/dashboard/agents").json()
        return next(a["status"] for a in rows if a["id"] == agent_id)

    def run_until(self, done: Any, max_rounds: int = 40) -> int:
        """Give every agent turns until done() is true. Returns the number of rounds used."""
        for rounds in range(1, max_rounds + 1):
            for agent in list(self.agents.values()):
                agent.run_once()
            if done():
                return rounds
        raise RuntimeError("Agents did not finish in time.")


def build_world(http: httpx.Client, admin_token: str, verbose: bool = True) -> World:
    """Fresh database, three owners, the requester and the three working agents."""
    world = World(http, admin_token, verbose)
    world.admin("/api/admin/reset")
    world.add_owner("Sunrise School", anchor=True)  # a verified human requester
    world.add_owner("Lab A")
    world.add_owner("Lab B")
    world.add_agent(TeacherDesk, "TeacherDesk", "Sunrise School")
    world.add_agent(Researcher, "Researcher", "Lab A")
    world.add_agent(Writer, "Writer", "Lab A")
    world.add_agent(Checker, "Checker", "Lab B")
    return world


def run_job(world: World, title: str = "The Water Cycle") -> dict[str, Any]:
    teacher: TeacherDesk = world.agents["TeacherDesk"]  # type: ignore[assignment]
    lesson = config.LESSON_PATH.read_text(encoding="utf-8")
    job_id = teacher.post_job(title, lesson)
    world.run_until(lambda: teacher.job(job_id)["status"] == "verified")
    return teacher.job(job_id)
