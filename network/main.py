"""FastAPI app. create_app() builds one network; tests build their own with a temp database."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

import config
from network.db import Database
from network.ratelimit import SQLiteRateLimiter
from network.routes_admin import router as admin_router
from network.routes_agents import router as agent_router

DASHBOARD_DIR = config.ROOT / "web" / "build"


def create_app(db_path: Path | str | None = None, admin_token: str | None = None) -> FastAPI:
    app = FastAPI(
        title="Agent Trust Network",
        description="Signed identity, discovery, trust and human control for AI agents.",
        version="1.0.0",
    )
    app.state.db = Database(db_path or config.DB_PATH)
    app.state.limiter = SQLiteRateLimiter(app.state.db)
    app.state.admin_token = config.ADMIN_TOKEN if admin_token is None else admin_token

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(agent_router)
    app.include_router(admin_router)

    # The Lovable dashboard, built to static files (python run.py build-dashboard).
    if (DASHBOARD_DIR / "index.html").exists():
        app.mount("/dashboard", StaticFiles(directory=DASHBOARD_DIR, html=True), name="dashboard")

        @app.get("/", include_in_schema=False)
        def home() -> RedirectResponse:
            return RedirectResponse("/dashboard/")

    return app


def __getattr__(name: str):
    """`network.main:app` for uvicorn, created only when asked for (tests make their own)."""
    if name == "app":
        globals()["app"] = create_app()
        return globals()["app"]
    raise AttributeError(name)
