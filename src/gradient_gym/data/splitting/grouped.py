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
    """Reserve whole validation and test groups before limiting Quick runs.

    Each holdout gets ceil(count * fraction) tasks; training gets the
    remainder. Quick takes a subset of each existing train/validation pool
    without moving excluded tasks into another partition.

    Args:
        count: Number of distinct source tasks, not traces.
        spec: Requested fractions of that source pool.
        profile: Effective task limits, if any.

    Raises:
        ValueError: If no training task remains or Quick cannot fit.
    """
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
    """Assign all traces of a task together using the split seed.

    Sorting distinct IDs before shuffling makes assignments independent of
    source row order. The returned lists contain task IDs, not row offsets.
    """
    groups = allocate_groups(len(ids), spec, profile)
    pool = sorted(ids)
    Random(spec.seed).shuffle(pool)
    return {
        "validation": pool[groups.validation],
        "test": pool[groups.test],
        "train": pool[groups.train],
    }
