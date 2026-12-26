"""Post-commit notifications and periodic journal refresh."""

import json
import os
from pathlib import Path
from typing import Any

from ..serialization import atomic_text
from .journal import refresh_journal
from .store import append

OUTPUT = Path("/output")


def emit(path: Path, stage: str, **values: Any) -> None:
    """Publish a new event only after the write transaction has committed."""
    event = append(path, stage, values)
    if event is None:
        return
    if os.getenv("GG_EVENT_STREAM") == "/output":
        encoded = json.dumps(event, allow_nan=False)
        print("GG_EVENT " + encoded, flush=True)
        atomic_text(OUTPUT / f"event-{event['id']:08d}.json", encoded)
    if event["id"] % 25 == 0:
        refresh_journal(path)
