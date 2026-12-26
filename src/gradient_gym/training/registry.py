"""Explicit method selection without importing model libraries during validation."""

from collections.abc import Callable

from .base import TrainingMethod


def _create_sft_method() -> TrainingMethod:
    from .sft import SupervisedFineTuning

    return SupervisedFineTuning()


TRAINING_METHODS: dict[str, Callable[[], TrainingMethod]] = {"sft": _create_sft_method}


def validate_training_method(method: str) -> None:
    """Raise ValueError before loss selection or allocation for unknown methods."""
    if method not in TRAINING_METHODS:
        choices = ", ".join(sorted(TRAINING_METHODS))
        raise ValueError(
            f"training.method: unsupported {method!r}; choose from: {choices}"
        )


def resolve_training_method(method: str) -> TrainingMethod:
    """Return a fresh method without creating a trainer or loading any weights."""
    validate_training_method(method)
    return TRAINING_METHODS[method]()
