"""Atomic local artifacts and append-only event log."""

import hashlib
import json
import os
import sqlite3
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(os.getenv("GG_HOME", "runs")).resolve()
Row = dict[str, Any]


def digest(obj: object) -> str:
    """Hash JSON content independently of dict key ordering."""
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()


def save(path: Path, obj: object) -> None:
    """Replace a complete JSON document atomically."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix("." + uuid.uuid4().hex)
    tmp.write_text(json.dumps(obj, allow_nan=False), encoding="utf8")
    tmp.replace(path)


def read(path: Path) -> Any:
    """Read an artifact produced by save."""
    return json.loads(path.read_text(encoding="utf8"))


def run_path(key: str) -> Path:
    """Reject arbitrary filesystem paths from adapters."""
    if uuid.UUID(key).hex != key:
        raise ValueError("Invalid run ID")
    return ROOT / key


def connect(path: Path) -> sqlite3.Connection:
    """Open the run-local event history."""
    db = sqlite3.connect(path / "events.sqlite")
    db.execute(
        "CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, payload TEXT NOT NULL)"
    )
    return db


def emit(path: Path, stage: str, **values: Any) -> None:
    """Publish after persisting; never conflate step and event identity."""
    payload = dict(
        version=1,
        run_id=path.name,
        stage=stage,
        time=datetime.now(UTC).isoformat(),
        **values,
    )
    with connect(path) as db:
        db.execute(
            "INSERT INTO events(payload) VALUES (?)",
            (json.dumps(payload, allow_nan=False),),
        )
    db.close()


def events(path: Path, after: int = 0) -> list[Row]:
    """Replay committed observations after a cursor."""
    db = connect(path)
    try:
        return [
            dict(id=i, **json.loads(p))
            for i, p in db.execute(
                "SELECT id,payload FROM events WHERE id>? ORDER BY id", (after,)
            )
        ]
    finally:
        db.close()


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
