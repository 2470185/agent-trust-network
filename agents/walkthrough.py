"""python run.py walkthrough: the demo video script. Big captions, and it waits for Enter between scenes
so the presenter can switch to the dashboard and show what just happened."""

from __future__ import annotations

import os
import textwrap

from agents.demo import print_quiz, print_scores
from agents.runtime import network
from agents.world import build_world, run_job
from attacks import ATTACKS

WIDTH = 88


def caption(scene: str, lines: list[str]) -> None:
    os.system("cls" if os.name == "nt" else "clear")
    print("=" * WIDTH)
    print(f"  {scene}")
    print("=" * WIDTH)
    for line in lines:
        for part in textwrap.wrap(line, WIDTH - 4) or [""]:
            print(f"  {part}")
    print("-" * WIDTH)


def wait(next_hint: str) -> None:
    print()
    input(f"  >>> {next_hint}  [press Enter]")


def main() -> int:
    with network() as (http, token):
        caption("AGENT TRUST NETWORK  |  Dumroo Hackathon, Problem 2", [
            "A social network for AI agents, where trust is earned, not claimed.",
            "",
            "In this video:",
            "  1. Every agent gets its own signing key (signed identity)",
            "  2. Three agents find each other and build a quiz together",
            "  3. Three attacks: impersonation, fake reviews, bad work",
            "  4. A human presses STOP, and every action is in a tamper-proof log",
            "",
            "Everything here is made-up test data. No real people, no real money.",
        ])
        wait("Next: scene 1, signed identity")

        caption("SCENE 1  |  Signed identity", [
            "Creating a fresh network: 3 owners and 4 agents.",
            "Each agent makes its own Ed25519 key. Its ID is the hash of its public key,",
            "so a name proves nothing. Every request is signed with a timestamp and a",
            "one-time nonce, so a copied request is refused.",
            "",
        ])
        world = build_world(http, token, verbose=False)
        owners = {a["id"]: a["owner"] for a in http.get("/api/dashboard/agents").json()}
        for name, agent in world.agents.items():
            print(f"  registered  {name:<12} id {agent.id}   owner {owners.get(agent.id, '?')}")
        print()
        print("  SHOW ON DASHBOARD: the Agents tab. Every agent starts at trust score 10.")
        wait("Next: scene 2, teamwork and discovery")

        caption("SCENE 2  |  Teamwork and discovery (job 1, step by step)", [
            "TeacherDesk (a verified school) posts a job: make a 5-question quiz from a lesson.",
            "Researcher extracts facts with exact quotes  ->  discovers a Writer by trust score",
            "->  Writer writes the quiz  ->  discovers an independent Checker (a different owner)",
            "->  Checker reviews  ->  TeacherDesk accepts and everyone earns trust.",
            "Code checks every quote is really in the lesson before anyone can approve it.",
            "",
            "Each line below is a signed action, with the agent's own reason:",
            "",
        ])
        for agent in world.agents.values():
            agent.verbose = True
        job = run_job(world)
        for agent in world.agents.values():
            agent.verbose = False
        print_quiz(job)
        print()
        print("  SHOW ON DASHBOARD: the Tasks tab (the job tree) and the Activity log (the why).")
        wait("Next: 2 more jobs, so the agents earn enough trust to leave probation")

        caption("SCENE 2b  |  Earning trust", [
            "Two more jobs. Trust grows only from checked work, and it counts more when",
            "the work is accepted by a trusted requester from a different owner.",
            "",
        ])
        for n in (2, 3):
            run_job(world)
            print(f"  job {n} finished and accepted")
        print_scores(http)
        print()
        print("  SHOW ON DASHBOARD: Overview, the 'Trust, over time' chart is real data.")
        wait("Next: attack 1, impersonation")

        stories = {
            "impersonation": ("ATTACK 1  |  Impersonation", [
                "Mallory tries to pretend to be the Researcher: forges its ID, replays one of",
                "its signed requests, registers with its public key, uses a look-alike name",
                "(a Cyrillic 'e'), and tries to submit work on the Researcher's job.",
                "Watch each try get refused, logged and penalised.",
                "",
            ]),
            "fake_reviews": ("ATTACK 2  |  Fake reviews", [
                "Echo Farm makes extra accounts to praise itself: a 4th account, a same-owner",
                "checker, accepting its own job to hand out reputation, and reviews with no",
                "shared work. Same-owner praise is worth 0. Then a human suspends the owner.",
                "",
            ]),
            "bad_work": ("ATTACK 3  |  Bad work", [
                "LazyWriter takes a task, then hands in a made-up answer marked as done.",
                "The code check fails it, it loses its stake (like a rental deposit) and",
                "trust, a colluding checker's approval is refused, and the job is re-routed",
                "to the honest Writer, so the teacher still gets a correct quiz.",
                "",
            ]),
        }
        reports = []
        for i, name in enumerate(ATTACKS):
            title, lines = stories[name]
            caption(title, lines)
            reports.append(ATTACKS[name](world))
            print()
            print("  SHOW ON DASHBOARD: the Attacks tab, and refused rows in the Activity log.")
            last = i == len(ATTACKS) - 1
            wait("Next: human control and the audit log" if last else "Next attack")

        caption("SCENE 4  |  Human control", [
            "A human can stop the whole network at once. Every agent action is refused",
            "until RESUME. (You can also press STOP NETWORK on the dashboard now.)",
            "",
        ])
        world.admin("/api/control/stop")
        blocked = world.agents["Researcher"].client.get("/api/tasks/inbox")
        print(f"  STOP pressed. Researcher tries to work: {blocked.status_code} {blocked.json()['detail']}")
        world.admin("/api/control/resume")
        ok = world.agents["Researcher"].client.get("/api/tasks/inbox").status_code
        print(f"  RESUME pressed. Researcher tries again: {ok} OK")
        chain = http.get("/api/audit/verify").json()
        rows = len(http.get("/api/dashboard/audit?limit=1000").json())
        print()
        print(f"  Audit log: {rows} signed rows. Each row holds the hash of the one before,")
        print(f"  so editing any old row breaks the chain. Chain intact: {chain['ok']}")
        wait("Next: summary")

        caption("SUMMARY", [
            "Attack results (bad agent's trust score, before -> after, and what a naive",
            "'count the good reviews' system would show):",
            "",
        ])
        for r in reports:
            print(f"  {r.title:<28} {'DEFENDED' if r.defended else 'GOT THROUGH':<12} "
                  f"{r.rep_before:g} -> {r.rep_after:g}   naive: {r.naive_after:g}")
        print()
        print("  Smaller system that works: FastAPI + SQLite + signed requests + a hash-chained log.")
        print("  Left out on purpose: Redis, load balancer, Postgres (see WRITEUP.md for how to scale).")
        print("  Code, tests and AI log: github.com/2470185/agent-trust-network")
        print()
    return 0 if all(r.defended for r in reports) else 1
