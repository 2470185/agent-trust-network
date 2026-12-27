"""What every agent has: its own key, a signed client, an LLM and a log line printer."""

from __future__ import annotations

import time
from typing import Any

import httpx

from agents.llm import LLM, get_llm
from agentsdk.client import SignedClient
from agentsdk.keys import KeyPair


class AgentError(RuntimeError):
    pass


class Agent:
    role = "agent"
    capabilities: list[str] = []
    permissions: list[str] = ["discover"]

    def __init__(self, name: str, http: httpx.Client, keys: KeyPair | None = None,
                 llm: LLM | None = None, verbose: bool = True):
        self.name = name
        self.keys = keys or KeyPair.generate()
        self.client = SignedClient(http, self.keys)
        self.llm = llm or get_llm()
        self.verbose = verbose

    @property
    def id(self) -> str:
        return self.keys.agent_id

    def say(self, text: str) -> None:
        if self.verbose:
            print(f"  [{self.name}] {text}")

    def call(self, method: str, path: str, body: Any = None) -> Any:
        """Signed request; raises AgentError with the server's reason on failure."""
        for attempt in range(4):
            response = self.client.get(path) if method == "GET" else self.client.post(path, body)
            if response.status_code != 429 or attempt == 3:
                break
            time.sleep(0.5 * (attempt + 1))  # polite back-off when rate limited
        if response.status_code >= 400:
            detail = response.json().get("detail") if response.headers.get(
                "content-type", "").startswith("application/json") else response.text
            raise AgentError(f"{response.status_code}: {detail}")
        return response.json()

    def discover(self, capability: str, **params: str) -> list[dict[str, Any]]:
        query = "&".join(f"{k}={v}" for k, v in {"capability": capability, **params}.items() if v)
        return self.call("GET", f"/api/discover?{query}")["candidates"]

    def inbox(self) -> list[dict[str, Any]]:
        return self.call("GET", "/api/tasks/inbox")

    def run_once(self) -> bool:
        """Do one step of work if there is any. Returns True if something happened."""
        return False
