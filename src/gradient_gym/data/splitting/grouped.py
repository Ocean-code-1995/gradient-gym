"""Deterministic allocation by task, independent of row order."""

from dataclasses import dataclass
from math import ceil
from random import Random

from gradient_gym.config.models.recipe import Profile, Split


QUICK_TRAIN = 16
QUICK_VALIDATION = 8


@dataclass(frozen=True)
class GroupSlices:
    """Offsets into the shuffled task pool, not row indices."""

    train: slice
    validation: slice
    test: slice


def allocate_groups(count: int, spec: Split, profile: Profile) -> GroupSlices:
    """Reserve complete holdouts before taking a Quick subset of either pool."""
    validation = ceil(count * spec.validation)
    end = validation + ceil(count * spec.test)
    train = count - end
    if train <= 0:
        raise ValueError("Too few groups to retain training data")
    if profile == "quick":
        if train < QUICK_TRAIN or validation < QUICK_VALIDATION:
            raise ValueError(
                f"data.split yields {train} train and {validation} validation IDs "
                f"from {count} tasks. Quick needs {QUICK_TRAIN} train and "
                f"{QUICK_VALIDATION} validation IDs; adjust the split ratios."
            )
        train, validation_limit = QUICK_TRAIN, QUICK_VALIDATION
    else:
        validation_limit = validation
    return GroupSlices(
        train=slice(end, end + train),
        validation=slice(0, validation_limit),
        test=slice(validation, end),
    )


def partition(ids: set[int], spec: Split, profile: Profile) -> dict[str, list[int]]:
    """Hold out whole tasks, then optionally subset the existing groups."""
    groups = allocate_groups(len(ids), spec, profile)
    pool = sorted(ids)
    Random(spec.seed).shuffle(pool)
    return {
        "validation": pool[groups.validation],
        "test": pool[groups.test],
        "train": pool[groups.train],
    }
