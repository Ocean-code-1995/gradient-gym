"""Deterministic allocation by task, independent of row order."""

from dataclasses import dataclass
from math import ceil
from random import Random

from gradient_gym.config.models.recipe import Split
from gradient_gym.config.profiles import EffectiveProfile


@dataclass(frozen=True)
class GroupSlices:
    """Offsets into the shuffled task pool, not row indices."""

    train: slice
    validation: slice
    test: slice


def allocate_groups(count: int, spec: Split, profile: EffectiveProfile) -> GroupSlices:
    """Reserve complete holdouts before taking a Quick subset of either pool."""
    validation = ceil(count * spec.validation)
    end = validation + ceil(count * spec.test)
    train = count - end
    if train <= 0:
        raise ValueError("Too few groups to retain training data")
    if profile.train_groups is not None and profile.validation_groups is not None:
        if train < profile.train_groups or validation < profile.validation_groups:
            raise ValueError(
                f"data.split yields {train} train and {validation} validation IDs "
                f"from {count} tasks. Quick needs {profile.train_groups} train and "
                f"{profile.validation_groups} validation IDs; adjust the split ratios."
            )
        train, validation_limit = profile.train_groups, profile.validation_groups
    else:
        validation_limit = validation
    return GroupSlices(
        train=slice(end, end + train),
        validation=slice(0, validation_limit),
        test=slice(validation, end),
    )


def partition(
    ids: set[int], spec: Split, profile: EffectiveProfile
) -> dict[str, list[int]]:
    """Hold out whole tasks, then optionally subset the existing groups."""
    groups = allocate_groups(len(ids), spec, profile)
    pool = sorted(ids)
    Random(spec.seed).shuffle(pool)
    return {
        "validation": pool[groups.validation],
        "test": pool[groups.test],
        "train": pool[groups.train],
    }
