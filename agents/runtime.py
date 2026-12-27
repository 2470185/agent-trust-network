"""Find the network server, or start one in the background for the demo and attack scripts."""

from __future__ import annotations

import secrets
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from urllib.parse import urlparse

import httpx

import config


def _healthy(url: str) -> bool:
    try:
        return httpx.get(f"{url}/health", timeout=1).status_code == 200
    except httpx.HTTPError:
        return False


@contextmanager
def network() -> Iterator[tuple[httpx.Client, str]]:
    """Yields (http client, admin token). Uses a running server if there is one."""
    url = config.NETWORK_URL
    if _healthy(url):
        if not config.ADMIN_TOKEN:
            raise SystemExit("A server is running but ADMIN_TOKEN is empty. Run: python run.py setup")
        with httpx.Client(base_url=url, timeout=30) as http:
            yield http, config.ADMIN_TOKEN
        return

    import uvicorn

    from network.main import create_app

    token = config.ADMIN_TOKEN or secrets.token_urlsafe(16)
    parsed = urlparse(url)
    server = uvicorn.Server(uvicorn.Config(create_app(admin_token=token), host=parsed.hostname or "127.0.0.1",
                                           port=parsed.port or 8000, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(100):
        if _healthy(url):
            break
        time.sleep(0.1)
    else:
        raise SystemExit(f"Could not start the server at {url}.")
    try:
        with httpx.Client(base_url=url, timeout=30) as http:
            yield http, token
    finally:
        server.should_exit = True
        thread.join(timeout=5)
