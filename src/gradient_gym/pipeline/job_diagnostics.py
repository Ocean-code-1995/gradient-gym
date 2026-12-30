"""Project an opt-in worker snapshot into safe, bounded display messages."""

import json
from collections import deque
from datetime import datetime

from gradient_gym.artifacts.events.observation import Observation
from gradient_gym.artifacts.storage import Row

_OPERATIONS = frozenset(
    """
dataset_loading dataset_split tokenization tokenizer_loading weight_loading
selection_application trainer_initialization gradient_preflight weight_sampling
optimizer_verification optimization validation update_verification serialization
adapter_save adapter_reload adapter_merge checkpoint_upload checkpoint_reload
""".split()
)


def _entry(line: str, key: str) -> Row | None:
    if len(line) > 4096:
        return None
    line = line.strip()
    if line in {"GG_SETUP started", "GG_SETUP ready"}:
        return {"level": "info", "message": "Environment " + line.split()[1]}
    if "GG_EVENT " not in line:
        return None
    event = Observation.model_validate(json.loads(line.split("GG_EVENT ", 1)[1]))
    if event.run_id != key:
        return None
    operation, _, result = (event.kind or "").rpartition("_")
    if operation in _OPERATIONS and result in {"started", "completed", "failed"}:
        message = operation.replace("_", " ").capitalize() + " " + result
    elif event.kind == "validation_first_batch":
        message = "Validation first batch"
    elif event.step is not None and event.step < 10**9:
        message = f"Optimizer step {event.step}"
    elif event.device:
        message = "Device reported"
    else:
        return None
    stamp = datetime.fromisoformat(event.time)
    return {
        "message": message,
        "level": "error" if result == "failed" else event.severity or "info",
        "time": stamp.timestamp() if stamp.tzinfo else None,
    }


class DiagnosticTail:
    """Collect fixed templates for one sync only; never retain provider strings."""

    def __init__(self) -> None:
        """Start an empty snapshot for a single request."""
        self.entries: deque[Row] = deque(maxlen=500)
        self.truncated = False
        self.unavailable = False

    def observe(self, line: str, key: str) -> None:
        """Skip malformed diagnostics without interrupting progress ingestion."""
        try:
            entry = _entry(line, key)
        except (ValueError, TypeError, OverflowError, OSError, RecursionError):
            return
        if entry:
            self.truncated |= len(self.entries) == self.entries.maxlen
            self.entries.append(entry)

    def snapshot(self) -> Row:
        """Return at most 500 fixed-size entries, each below 256 bytes."""
        return {
            "entries": list(self.entries),
            "truncated": self.truncated,
            "unavailable": self.unavailable,
        }
