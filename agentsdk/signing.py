"""Signing rules shared by the server and every agent.

Analogy: a wax seal. Anyone can write a name on an envelope, but only the holder of the
private key can press a seal that the public key recognises.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from nacl.exceptions import BadSignatureError
from nacl.signing import SigningKey, VerifyKey

import config

HEADER_AGENT = "X-Agent-Id"
HEADER_TIMESTAMP = "X-Timestamp"
HEADER_NONCE = "X-Nonce"
HEADER_SIGNATURE = "X-Signature"


def canonical_json(data: Any) -> bytes:
    """One exact byte form for a JSON value, so both sides hash the same bytes."""
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def agent_id_from_public_key(public_key_hex: str) -> str:
    """An agent's ID is derived from its key, so the ID cannot be claimed without the key."""
    return sha256_hex(bytes.fromhex(public_key_hex))[: config.AGENT_ID_LENGTH]


def request_message(method: str, path: str, body: bytes, timestamp: str, nonce: str) -> bytes:
    """The exact text that is signed for every request."""
    return "\n".join([method.upper(), path, sha256_hex(body), timestamp, nonce]).encode()


def sign(signing_key: SigningKey, message: bytes) -> str:
    return signing_key.sign(message).signature.hex()


def verify(public_key_hex: str, message: bytes, signature_hex: str) -> bool:
    try:
        VerifyKey(bytes.fromhex(public_key_hex)).verify(message, bytes.fromhex(signature_hex))
        return True
    except (BadSignatureError, ValueError):
        return False
