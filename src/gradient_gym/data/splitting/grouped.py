"""Deterministic allocation by task, independent of row order."""

from math import ceil
from random import Random

from gradient_gym.config.models.recipe import Profile, Split


def partition(ids: set[int], spec: Split, profile: Profile) -> dict[str, list[int]]:
    """Hold out whole tasks, then optionally subset the existing groups."""
    pool = sorted(ids)
    Random(spec.seed).shuffle(pool)
    n = ceil(len(ids) * spec.validation)
    end = n + ceil(len(ids) * spec.test)
    if end >= len(ids):
        raise ValueError("Too few groups to retain training data")
    groups = {"validation": pool[:n], "test": pool[n:end], "train": pool[end:]}
    if profile == "quick":
        if len(pool) - end < 16 or n < 8:
            raise ValueError("Quick needs 16 train and 8 validation IDs")
        groups.update(train=pool[end : end + 16], validation=pool[:8])
    return groups
