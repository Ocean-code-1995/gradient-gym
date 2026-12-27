"""Explicit method selection without importing model libraries during validation."""

from collections.abc import Callable

from gradient_gym.config.methods import validate_training_method

from .base import TrainingMethod


def _create_sft_method() -> TrainingMethod:
    from .sft import SupervisedFineTuning

    return SupervisedFineTuning()


TRAINING_METHODS: dict[str, Callable[[], TrainingMethod]] = {"sft": _create_sft_method}


def resolve_training_method(method: str) -> TrainingMethod:
    """Resolve a validated recipe identifier to a new training method.

    Only "sft" is registered. Constructing the method does not load model
    weights or initialize a trainer.

    Raises:
        ValueError: If the recipe names an unsupported method.
    """
    validate_training_method(method)
    return TRAINING_METHODS[method]()
