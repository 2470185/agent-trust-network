"""Generate, save and load Ed25519 keys. Private keys live in keys/ (git-ignored)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from nacl.signing import SigningKey

import config
from agentsdk.signing import agent_id_from_public_key


@dataclass(frozen=True)
class KeyPair:
    signing_key: SigningKey

    @property
    def public_key_hex(self) -> str:
        return self.signing_key.verify_key.encode().hex()

    @property
    def agent_id(self) -> str:
        return agent_id_from_public_key(self.public_key_hex)

    @classmethod
    def generate(cls) -> KeyPair:
        return cls(SigningKey.generate())


def load_or_create(name: str, keys_dir: Path | None = None) -> KeyPair:
    """Load keys/<name>.key, or create it the first time. The file holds the private seed."""
    folder = keys_dir or config.KEYS_DIR
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{name}.key"
    if path.exists():
        return KeyPair(SigningKey(bytes.fromhex(path.read_text().strip())))
    pair = KeyPair.generate()
    path.write_text(pair.signing_key.encode().hex())
    return pair
