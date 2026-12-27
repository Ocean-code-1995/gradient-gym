"""Transactional event persistence and cursor reads. No output side effects."""

import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from ..fingerprints import digest
from ..layout import component, file, identity
from ..redaction import redact
from ..serialization import Row, read

TERMINAL = {"succeeded", "failed", "cancelled", "interrupted"}


def append(path: Path, stage: str, values: Row) -> Row | None:
    """Commit one event and assign its run-local cursor inside SQLite.

    An optional event_id deduplicates retries within stage and attempt.
    An identical retry returns None; changed values under that key fail.
    The publisher notifies observers only after this transaction returns.
    """
    if {"id", "run_id", "version", "time"} & values.keys():
        raise ValueError("Event identity and time are assigned by the store")
    payload = dict(
        version=1,
        run_id=identity(path),
        stage=redact(stage),
        time=datetime.now(UTC).isoformat(),
        **redact(values),
    )
    target = file(path, "events.sqlite")
    if read(component(path, "manifest.json"))["status"] != "running":
        raise ValueError("Run is sealed")
    target.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(target)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute(
            "CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, payload TEXT NOT NULL)"
        )
        if "event_id" in payload:
            db.execute(
                "CREATE TABLE IF NOT EXISTS seen (key TEXT PRIMARY KEY, fingerprint TEXT)"
            )
            key = json.dumps([stage, payload.get("attempt"), payload["event_id"]])
            fp = digest(redact(values))
            prev = db.execute(
                "SELECT fingerprint FROM seen WHERE key=?", (key,)
            ).fetchone()
            if prev:
                if prev[0] != fp:
                    raise ValueError("Conflicting duplicate event")
                return None
            db.execute("INSERT INTO seen VALUES (?,?)", (key, fp))
        last = db.execute(
            "SELECT payload FROM events ORDER BY id DESC LIMIT 1"
        ).fetchone()
        if last and json.loads(last[0]).get("status") in TERMINAL:
            raise ValueError(
                "Pending publication; cannot append after the terminal event"
            )
        cursor = db.execute(
            "INSERT INTO events(payload) VALUES (?)",
            (json.dumps(payload, allow_nan=False),),
        )
        return {"id": cursor.lastrowid, **payload}


def events(path: Path, after: int = 0, *, internal: bool = False) -> list[Row]:
    """Read events strictly after a run-local cursor, not a training step.

    Live readers use SQLite and hide the terminal event until publication.
    Finalization uses internal reads to include that event. Sealed runs replay
    the portable JSONL snapshot without requiring the live database.
    """
    journal = component(path, "logs/events.jsonl")
    target = file(path, "events.sqlite")
    if read(component(path, "manifest.json"))["status"] != "running":
        return [
            r
            for line in journal.read_text().splitlines()
            if (r := json.loads(line))["id"] > after
        ]
    if not target.exists():
        return []
    db = sqlite3.connect(target.as_uri() + "?mode=ro", uri=True)
    try:
        rows = [
            dict(id=i, **json.loads(p))
            for i, p in db.execute(
                "SELECT id,payload FROM events WHERE id>? ORDER BY id", (after,)
            )
        ]
    finally:
        db.close()
    if internal:
        return rows
    return [r for r in rows if r.get("status") not in TERMINAL]
