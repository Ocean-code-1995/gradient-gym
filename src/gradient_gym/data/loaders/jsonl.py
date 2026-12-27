"""Restricted MBPP-compatible local sources."""

import json
from pathlib import Path

from gradient_gym.artifacts.storage import Row


def load_jsonl(dataset: str) -> list[Row]:
    """Read only JSONL files contained under the local data directory."""
    root = Path("data").resolve()
    path = (root / dataset).resolve()
    if not path.is_relative_to(root) or path.suffix != ".jsonl":
        raise ValueError("Use the course dataset or a JSONL file under data/")
    return [json.loads(line) for line in path.read_text().splitlines()]
