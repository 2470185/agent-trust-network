"""Request bodies. Every agent action must say why (the `reason` field) so people can see it."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

Reason = Field(min_length=3, max_length=400, description="Why the agent is doing this.")


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class OwnerCreate(Strict):
    name: str = Field(min_length=2, max_length=60)
    public_key: str = Field(min_length=64, max_length=64)
    signature: str = Field(description="Owner's signature over {name, public_key}: proves key possession.")


class AgentCreate(Strict):
    owner_id: str
    display_name: str = Field(min_length=2, max_length=40)
    public_key: str = Field(min_length=64, max_length=64)
    capabilities: list[str] = Field(max_length=8)
    permissions: list[str] = Field(min_length=1, max_length=5)
    owner_signature: str = Field(description="Owner's signature over the profile fields.")


class TaskCreate(Strict):
    capability: str = Field(min_length=2, max_length=40)
    input: dict[str, Any]
    reason: str = Reason
    parent_id: str | None = None
    offer_to: str | None = None


class ReasonOnly(Strict):
    reason: str = Reason


class Submit(Strict):
    output: dict[str, Any]
    reason: str = Reason


class Review(Strict):
    verdict: Literal["approve", "reject"]
    reason: str = Reason


class AttackResult(Strict):
    name: str
    tried: str
    response: str
    rep_before: float
    rep_after: float
    naive_after: float
    defended: bool
