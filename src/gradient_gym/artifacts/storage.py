"""Atomic local artifacts and append-only event log."""

import hashlib
import json
import os
import re
import sqlite3
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .layout import ROOT as ROOT
from .layout import file, identity, locate

Row = dict[str, Any]


def digest(obj: object) -> str:
    """Hash JSON content independently of dict key ordering."""
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()


def redact(value: Any) -> Any:
    """Strip credentials from portable metadata and telemetry."""
    if isinstance(value, dict):
        return {
            k: (
                "[redacted]"
                if re.search(
                    r"(?i)(^|_)(token|secret|password|api_key|authorization|credentials)$",
                    k,
                )
                else redact(v)
            )
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [redact(v) for v in value]
    if isinstance(value, str):
        if value == "hf_training_agents_fundamentals":
            return value
        return re.sub(
            r"(?i)https?://[^/\s]*@|(?:hf_|ghp_|sk-|github_pat_)[\w-]{8,}|(?:bearer\s+|(?:token|password|api_key|secret)\s*[:=]\s*)\S+",
            "[redacted]",
            value,
        )
    return value


def atomic_text(path: Path, text: str) -> None:
    """Publish only complete UTF-8 documents."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix("." + uuid.uuid4().hex)
    tmp.write_text(text, encoding="utf8")
    tmp.replace(path)


def save(path: Path, obj: object) -> None:
    """Replace a complete JSON document atomically."""
    atomic_text(path, json.dumps(obj, allow_nan=False))


def read(path: Path) -> Any:
    """Read an artifact produced by save."""
    return json.loads(path.read_text(encoding="utf8"))


def run_path(key: str) -> Path:
    """Reject arbitrary filesystem paths from adapters."""
    return locate(key)


def connect(path: Path) -> sqlite3.Connection:
    """Open the run-local event history."""
    target = file(path, "events.sqlite")
    target.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(target)
    db.execute(
        "CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, payload TEXT NOT NULL)"
    )
    return db


def emit(path: Path, stage: str, **values: Any) -> None:
    """Publish after persisting; never conflate step and event identity."""
    payload = dict(
        version=1,
        run_id=identity(path),
        stage=stage,
        time=datetime.now(UTC).isoformat(),
        **values,
    )
    payload = redact(payload)
    if read(path / "manifest.json")["status"] != "running":
        raise ValueError("Run is sealed")
    with connect(path) as db:
        db.execute("BEGIN IMMEDIATE")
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
                return
            db.execute("INSERT INTO seen VALUES (?,?)", (key, fp))
        cursor = db.execute(
            "INSERT INTO events(payload) VALUES (?)",
            (json.dumps(payload, allow_nan=False),),
        )
    db.close()
    if os.getenv("GG_EVENT_STREAM") == "/output":
        encoded = json.dumps({"id": cursor.lastrowid, **payload})
        print("GG_EVENT " + encoded, flush=True)
        Path(f"/output/event-{cursor.lastrowid:08d}.json").write_text(encoded)
    if cursor.lastrowid and cursor.lastrowid % 25 == 0:
        from .analytics import journal

        journal(path)


def events(path: Path, after: int = 0, *, internal: bool = False) -> list[Row]:
    """Replay committed observations after a cursor."""
    journal = path / "logs/events.jsonl"
    target = file(path, "events.sqlite")
    if read(path / "manifest.json")["status"] != "running":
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
    return [
        r
        for r in rows
        if r.get("status") not in {"succeeded", "failed", "cancelled", "interrupted"}
    ]


def candidate_digest(folder: Path) -> str:
    """Fingerprint the complete model and tokenizer without loading into memory."""
    files = {}
    for path in sorted(folder.iterdir()):
        if path.is_symlink() or not path.is_file():
            raise ValueError("Unexpected entry in saved candidate")
        with path.open("rb") as stream:
            files[path.name] = hashlib.file_digest(stream, "sha256").hexdigest()
    if not any(name.endswith(".safetensors") for name in files):
        raise ValueError("Missing candidate weights")
    return digest(files)
