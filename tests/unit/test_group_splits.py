"""Generated invariants for whole-task holdouts and Quick subsets."""

from math import ceil
from random import Random

import pytest

from gradient_gym.config.models.recipe import Split
from gradient_gym.config.profiles import QUICK, EffectiveProfile
from gradient_gym.data.splitting.grouped import partition

DEVELOPMENT = EffectiveProfile(
    version=1,
    profile="development",
    train_groups=None,
    validation_groups=None,
    max_steps=None,
    eval_steps=5,
    attempts=3,
)


@pytest.mark.parametrize("seed", [0, 42, 2**32 - 1])
@pytest.mark.parametrize(
    "validation,test", [(0, 0), (0.1, 0), (0.1, 0.1), (0.25, 0.25)]
)
def test_group_invariants(seed: int, validation: float, test: float) -> None:
    spec = Split(
        train=1 - validation - test, validation=validation, test=test, seed=seed
    )
    rng = Random(seed)
    for n in [0, 1, 2, 3, 24, 80, 385, *rng.sample(range(4, 200), 12)]:
        ids = rng.sample(range(10000), n)
        holdout = ceil(n * validation) + ceil(n * test)
        if n <= holdout:
            with pytest.raises(ValueError, match="Too few groups"):
                partition(set(ids), spec, DEVELOPMENT)
            continue
        groups = partition(set(ids), spec, DEVELOPMENT)
        assert groups == partition(set(reversed(ids)), spec, DEVELOPMENT)
        assert sorted(sum(groups.values(), [])) == sorted(ids)
        assert len(groups["validation"]) == ceil(n * validation)
        assert len(groups["test"]) == ceil(n * test)
        if len(groups["train"]) >= 16 and len(groups["validation"]) >= 8:
            quick = partition(set(ids), spec, QUICK)
            assert quick["train"] == groups["train"][:16]
            assert quick["validation"] == groups["validation"][:8]
            assert quick["test"] == groups["test"]
        else:
            with pytest.raises(ValueError, match="Quick needs"):
                partition(set(ids), spec, QUICK)


def test_seed_changes_allocation_not_group_counts() -> None:
    ids = set(range(100))
    spec = Split(train=0.8, validation=0.1, test=0.1)
    first = partition(ids, spec, DEVELOPMENT)
    other = partition(ids, spec.model_copy(update={"seed": 43}), DEVELOPMENT)
    assert set(first["train"]) != set(other["train"])
    assert {k: len(v) for k, v in first.items()} == {
        k: len(v) for k, v in other.items()
    }
