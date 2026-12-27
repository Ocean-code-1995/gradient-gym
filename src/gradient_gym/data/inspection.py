"""Display sampling of verified rows."""

from random import Random
from typing import Any

from gradient_gym.artifacts.storage import Row


def sample_examples(payload: Row, tokenizer: Any, seed: int, sample: int) -> list[Row]:
    """Sample up to the requested number of verified rows for display.

    The seed controls only inspection. Each fraction counts supervised
    positions divided by retained tokens, including context in the denominator.
    """
    data = [
        dict(partition=k, **r)
        for k, rows in payload["partitions"].items()
        for r in rows
    ]
    result = Random(seed).sample(data, min(sample, len(data)))
    for row in result:
        row["tokens"] = tokenizer.convert_ids_to_tokens(row["input_ids"])
        row["fraction"] = sum(t != -100 for t in row["labels"]) / len(row["labels"])
    return result
