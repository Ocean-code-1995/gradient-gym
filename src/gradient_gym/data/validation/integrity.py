"""Trace isolation across task groups."""

from collections import Counter

from gradient_gym.artifacts.storage import Row


def count_isolated_rows(
    rows: list[Row], fingerprints: list[str], groups: dict[str, list[int]]
) -> Counter[str]:
    """Count selected rows and reject messages shared across partitions.

    Fingerprints correspond to rows in source order. Repeated conversations
    within a partition count separately; unselected Quick rows do not count.
    """
    assignment = {k: name for name, keys in groups.items() for k in keys}
    seen: dict[str, str] = {}
    counts: Counter[str] = Counter()
    for row, key in zip(rows, fingerprints, strict=True):
        group = assignment.get(row["task_id"])
        if group:
            if seen.setdefault(key, group) != group:
                raise ValueError("Duplicate trace crosses split boundary")
            counts[group] += 1
    return counts
