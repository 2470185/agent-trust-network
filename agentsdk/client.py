"""SignedClient: every request carries the agent's ID, a timestamp, a one-time nonce and a
signature. Good agents and attack agents use this same client, so attacks are honest."""

from __future__ import annotations

import secrets
import time
from dataclasses import dataclass
from typing import Any

import httpx

from agentsdk.keys import KeyPair
from agentsdk.signing import (
    HEADER_AGENT,
    HEADER_NONCE,
    HEADER_SIGNATURE,
    HEADER_TIMESTAMP,
    canonical_json,
    request_message,
    sign,
)


@dataclass
class SignedRequest:
    """A fully built request. Attack scripts keep one to replay or tamper with it."""

    method: str
    path: str
    body: bytes
    headers: dict[str, str]


class SignedClient:
    def __init__(self, http: httpx.Client, keys: KeyPair, agent_id: str | None = None):
        self.http = http
        self.keys = keys
        # Normally the ID comes from our own key. An impersonator can claim someone else's.
        self.agent_id = agent_id or keys.agent_id

    def build(self, method: str, path: str, json_body: Any = None) -> SignedRequest:
        body = b"" if json_body is None else canonical_json(json_body)
        timestamp = str(int(time.time()))
        nonce = secrets.token_hex(16)
        signature = sign(self.keys.signing_key, request_message(method, path, body, timestamp, nonce))
        headers = {
            HEADER_AGENT: self.agent_id,
            HEADER_TIMESTAMP: timestamp,
            HEADER_NONCE: nonce,
            HEADER_SIGNATURE: signature,
            "Content-Type": "application/json",
        }
        return SignedRequest(method.upper(), path, body, headers)

    def send(self, request: SignedRequest) -> httpx.Response:
        return self.http.request(
            request.method, request.path, content=request.body, headers=request.headers
        )

    def get(self, path: str) -> httpx.Response:
        return self.send(self.build("GET", path))

    def post(self, path: str, json_body: Any = None) -> httpx.Response:
        return self.send(self.build("POST", path, json_body if json_body is not None else {}))
