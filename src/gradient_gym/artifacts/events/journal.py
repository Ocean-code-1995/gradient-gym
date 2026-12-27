"""Portable JSONL snapshots of the committed SQLite cursor."""

import fcntl
import json
from pathlib import Path

from ..layout import component
from ..serialization import Row, atomic_text, read
from .store import TERMINAL, events


def refresh_journal(path: Path, *, final: bool = False) -> list[Row]:
    """Serialize snapshot replacement so a delayed refresh cannot undo sealing."""
    with component(path, ".live/journal.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if read(component(path, "manifest.json"))["status"] != "running":
            return events(path)
        rows = events(path, internal=True)
        if not final and rows and rows[-1].get("status") in TERMINAL:
            return rows
        atomic_text(
            component(path, "logs/events.jsonl"),
            "".join(json.dumps(row, allow_nan=False) + "\n" for row in rows),
        )
        return rows
