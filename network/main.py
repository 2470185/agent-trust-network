"""FastAPI app. Every agent request will pass the front door in identity.py (checkpoint 2)."""

from __future__ import annotations

from fastapi import FastAPI

app = FastAPI(
    title="Agent Trust Network",
    description="Signed identity, discovery, trust and human control for AI agents.",
    version="0.1.0",
)


@app.get("/health")
def health() -> dict[str, str]:
    """Liveness check used by run.py and the tests."""
    return {"status": "ok"}
