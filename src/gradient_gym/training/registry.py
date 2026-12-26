"""Explicit method selection without importing model libraries during validation."""

from collections.abc import Callable

from .base import TrainingStage


def _sft() -> TrainingStage:
    from .sft import SFTStage

    return SFTStage()


_STAGES: dict[str, Callable[[], TrainingStage]] = {"sft": _sft}


def validate_training_method(method: str) -> None:
    """Raise ValueError before loss selection or allocation for unknown methods."""
    if method not in _STAGES:
        choices = ", ".join(sorted(_STAGES))
        raise ValueError(
            f"training.method: unsupported {method!r}; choose from: {choices}"
        )


def resolve_training_stage(method: str) -> TrainingStage:
    """Return a fresh stage without creating a trainer or loading any weights."""
    validate_training_method(method)
    return _STAGES[method]()
