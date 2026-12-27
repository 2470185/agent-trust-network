"""One entry point that works the same on Windows, macOS and Linux (no make needed).

    python run.py setup                 # create .env (with a random admin token) and keys/
    python run.py server                # start the network server on NETWORK_URL
    python run.py demo                  # 3 agents finish one quiz task together
    python run.py dashboard             # open the dashboard (log, scores, STOP button)
    python run.py attack <name>         # impersonation | fake_reviews | bad_work | all
    python run.py test                  # ruff + pytest
"""

from __future__ import annotations

import argparse
import secrets
import shutil
import subprocess
import sys
from urllib.parse import urlparse

import config

ATTACKS = ("impersonation", "fake_reviews", "bad_work")


def cmd_setup(_: argparse.Namespace) -> int:
    env_path = config.ROOT / ".env"
    if not env_path.exists():
        text = (config.ROOT / ".env.example").read_text(encoding="utf-8")
        text = text.replace("ADMIN_TOKEN=", f"ADMIN_TOKEN={secrets.token_urlsafe(24)}", 1)
        env_path.write_text(text, encoding="utf-8")
        print("Created .env with a random ADMIN_TOKEN (never commit this file).")
    else:
        print(".env already exists; left as is.")
    config.KEYS_DIR.mkdir(exist_ok=True)
    config.REPORTS_DIR.mkdir(exist_ok=True)
    print(f"Keys folder ready: {config.KEYS_DIR}")
    return 0


def cmd_server(_: argparse.Namespace) -> int:
    url = urlparse(config.NETWORK_URL)
    import uvicorn

    uvicorn.run("network.main:app", host=url.hostname or "127.0.0.1", port=url.port or 8000)
    return 0


def cmd_demo(_: argparse.Namespace) -> int:
    print("Not built yet: the end-to-end demo arrives in checkpoint 3.")
    return 1


def cmd_dashboard(_: argparse.Namespace) -> int:
    """Open the dashboard. The server serves the built Lovable app at /dashboard/."""
    import webbrowser

    url = f"{config.NETWORK_URL}/dashboard/"
    print(f"Opening {url} (start the server first: python run.py server)")
    webbrowser.open(url)
    return 0


def cmd_attack(args: argparse.Namespace) -> int:
    print(f"Not built yet: the '{args.name}' attack arrives in checkpoint 5.")
    return 1


def cmd_test(_: argparse.Namespace) -> int:
    if shutil.which("ruff") or _has_module("ruff"):
        lint = subprocess.call([sys.executable, "-m", "ruff", "check", str(config.ROOT)])
        if lint != 0:
            return lint
    return subprocess.call([sys.executable, "-m", "pytest"], cwd=config.ROOT)


def _has_module(name: str) -> bool:
    import importlib.util

    return importlib.util.find_spec(name) is not None


def main() -> int:
    parser = argparse.ArgumentParser(description="Agent Trust Network")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("setup").set_defaults(func=cmd_setup)
    sub.add_parser("server").set_defaults(func=cmd_server)
    sub.add_parser("demo").set_defaults(func=cmd_demo)
    sub.add_parser("dashboard").set_defaults(func=cmd_dashboard)
    attack = sub.add_parser("attack")
    attack.add_argument("name", choices=(*ATTACKS, "all"))
    attack.set_defaults(func=cmd_attack)
    sub.add_parser("test").set_defaults(func=cmd_test)
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
