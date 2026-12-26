"""Atomic text and JSON files shared by live and portable artifacts."""

import json
import uuid
from pathlib import Path
from typing import Any

Row = dict[str, Any]


def atomic_text(path: Path, text: str) -> None:
    """Publish only complete UTF-8 documents."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix("." + uuid.uuid4().hex)
    try:
        tmp.write_text(text, encoding="utf8")
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def save(path: Path, obj: object) -> None:
    """Replace a complete JSON document atomically."""
    atomic_text(path, json.dumps(obj, allow_nan=False))


def read(path: Path) -> Any:
    """Read an artifact produced by save."""
    return json.loads(path.read_text(encoding="utf8"))
