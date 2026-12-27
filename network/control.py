"""Kill switch, enforced by the server (like cutting power, not asking machines to stop)."""

from __future__ import annotations

from network.db import Database

STOP_KEY = "network_stopped"


def is_stopped(db: Database) -> bool:
    row = db.one("SELECT value FROM control WHERE key = ?", (STOP_KEY,))
    return bool(row and row["value"] == "1")


def set_stopped(db: Database, stopped: bool) -> None:
    db.execute(
        "INSERT INTO control (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (STOP_KEY, "1" if stopped else "0"),
    )


def release_open_work(db: Database, agent_ids: list[str]) -> int:
    """When agents are suspended, their unfinished tasks go back on the board."""
    if not agent_ids:
        return 0
    marks = ",".join("?" * len(agent_ids))
    cur = db.execute(
        f"UPDATE tasks SET status = 'open', assignee_id = NULL, offered_to = NULL "  # noqa: S608
        f"WHERE status IN ('claimed', 'offered') AND (assignee_id IN ({marks}) OR offered_to IN ({marks}))",
        tuple(agent_ids) * 2,
    )
    return cur.rowcount
