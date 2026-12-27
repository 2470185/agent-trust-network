"""Shared helpers: a bootstrapped honest network, and one report format for every attack."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

import config
from agents.world import World, build_world, run_job


@dataclass
class AttackReport:
    name: str
    title: str
    tried: str
    response: str
    rep_before: float
    rep_after: float
    naive_after: float
    defended: bool
    steps: list[tuple[str, str]] = field(default_factory=list)  # (what was tried, what happened)

    def dashboard_row(self) -> dict:
        row = asdict(self)
        row.pop("steps")
        row.pop("title")
        return row


def honest_world(http, admin_token: str, verbose: bool = True) -> World:
    """A fresh network where the 3 good agents have finished 3 jobs and left probation."""
    world = build_world(http, admin_token, verbose=False)
    for _ in range(3):
        run_job(world)
    for agent in world.agents.values():
        agent.verbose = verbose
    return world


def step(report: AttackReport, tried: str, response) -> int:
    """Record one attempt and the network's answer (HTTP status + reason)."""
    try:
        detail = response.json().get("detail", "")
    except ValueError:
        detail = response.text
    outcome = f"{response.status_code} {detail}".strip()
    report.steps.append((tried, outcome))
    print(f"    tried: {tried}\n      -> {outcome}")
    return response.status_code


def publish(world: World, report: AttackReport) -> None:
    world.admin("/api/admin/attack-results", report.dashboard_row())
    print()
    print(f"  RESULT: {'DEFENDED' if report.defended else 'GOT THROUGH'}")
    print(f"  Reputation of the bad agent: {report.rep_before:g} -> {report.rep_after:g}"
          f" (a naive 'count the good reviews' system would show {report.naive_after:g})")
    config.REPORTS_DIR.mkdir(exist_ok=True)
    lines = [f"## {report.title}", "", f"- **Tried:** {report.tried}", f"- **Network response:** {report.response}",
             f"- **Reputation:** {report.rep_before:g} -> {report.rep_after:g} "
             f"(naive system: {report.naive_after:g})",
             f"- **Result:** {'defended' if report.defended else 'got through'}", "", "| Attempt | Network answer |",
             "| --- | --- |", *[f"| {t} | {o} |" for t, o in report.steps], ""]
    path = config.REPORTS_DIR / f"{report.name}.md"
    path.write_text("\n".join(lines), encoding="utf-8")
