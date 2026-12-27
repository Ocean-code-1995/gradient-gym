"""Restricted MBPP-compatible local sources."""

import json
from pathlib import Path

from gradient_gym.artifacts.storage import Row


def load_jsonl(dataset: str) -> list[Row]:
    """Read MBPP-compatible JSONL under data/ without filtering rows.

    Resolve the path before checking containment. Trace validation belongs
    to the pipeline so rejected examples can be reported together.
    """
    root = Path("data").resolve()
    path = (root / dataset).resolve()
    if not path.is_relative_to(root) or path.suffix != ".jsonl":
        raise ValueError("Use the course dataset or a JSONL file under data/")
    return [json.loads(line) for line in path.read_text().splitlines()]
