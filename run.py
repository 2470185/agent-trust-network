"""One entry point that works the same on Windows, macOS and Linux (no make needed).

    python run.py setup                 # create .env (with a random admin token) and keys/
    python run.py server                # start the network server on NETWORK_URL
    python run.py demo                  # 3 agents finish one quiz task together
    python run.py dashboard             # open the dashboard (log, scores, STOP button)
    python run.py attack <name>         # impersonation | fake_reviews | bad_work | all
    python run.py test                  # ruff + pytest
    python run.py build-dashboard       # rebuild the Lovable dashboard into web/build (needs Node)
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
    from agents.demo import main

    return main()


def cmd_walkthrough(_: argparse.Namespace) -> int:
    """The demo video script: captions for each scene, waits for Enter between scenes."""
    from agents.walkthrough import main

    return main()


def cmd_dashboard(_: argparse.Namespace) -> int:
    """Open the dashboard. The server serves the built Lovable app at /dashboard/."""
    import webbrowser

    url = f"{config.NETWORK_URL}/dashboard/"
    print(f"Opening {url} (start the server first: python run.py server)")
    webbrowser.open(url)
    return 0


def cmd_attack(args: argparse.Namespace) -> int:
    from agents.runtime import network
    from attacks import ATTACKS
    from attacks.common import honest_world

    names = list(ATTACKS) if args.name == "all" else [args.name]
    with network() as (http, token):
        print("Setting up a fresh network and running 3 honest jobs first, so the good agents have earned trust.")
        world = honest_world(http, token)
        reports = [ATTACKS[name](world) for name in names]
    print("\n=== Summary ===")
    for r in reports:
        print(f"  {r.title:<28} {'DEFENDED' if r.defended else 'GOT THROUGH':<12} "
              f"bad agent {r.rep_before:g} -> {r.rep_after:g} (naive: {r.naive_after:g})")
    print(f"  Details: {config.REPORTS_DIR}")
    return 0 if all(r.defended for r in reports) else 1


def cmd_build_dashboard(_: argparse.Namespace) -> int:
    """Build the Lovable dashboard and copy the static files to web/build (needs Node 20+)."""
    web = config.ROOT / "web"
    npm = shutil.which("npm")
    if npm is None:
        print("npm not found. Install Node.js 22 LTS, or use the committed web/build as it is.")
        return 1
    if not (web / "node_modules").exists():
        # --legacy-peer-deps works around an npm crash on this project's dependency tree.
        if subprocess.call([npm, "install", "--legacy-peer-deps", "--no-audit", "--no-fund"], cwd=web) != 0:
            return 1
    if subprocess.call([npm, "run", "build"], cwd=web) != 0:
        return 1
    for candidate in (web / "dist" / "client", web / ".output" / "public"):
        if (candidate / "index.html").exists():
            target = web / "build"
            shutil.rmtree(target, ignore_errors=True)
            shutil.copytree(candidate, target)
            print(f"Dashboard built: {target} (served at /dashboard/)")
            return 0
    print("Build finished but no index.html was found.")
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
    for stream in (sys.stdout, sys.stderr):  # Windows consoles: never crash on a non-ASCII name
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    parser = argparse.ArgumentParser(description="Agent Trust Network")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("setup").set_defaults(func=cmd_setup)
    sub.add_parser("server").set_defaults(func=cmd_server)
    sub.add_parser("demo").set_defaults(func=cmd_demo)
    sub.add_parser("walkthrough").set_defaults(func=cmd_walkthrough)
    sub.add_parser("dashboard").set_defaults(func=cmd_dashboard)
    attack = sub.add_parser("attack")
    attack.add_argument("name", choices=(*ATTACKS, "all"))
    attack.set_defaults(func=cmd_attack)
    sub.add_parser("test").set_defaults(func=cmd_test)
    sub.add_parser("build-dashboard").set_defaults(func=cmd_build_dashboard)
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
