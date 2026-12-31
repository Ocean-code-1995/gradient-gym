"""Immutable settings shared by preflight, workers and experiment records."""

from typing import Literal, Self

from pydantic import ConfigDict, Field, model_validator

from .learning_rate import RateWarning, warning
from .models.recipe import Contract, Profile, Recipe


class EffectiveProfile(Contract):
    """Freeze effective limits for the worker and subsequent receipt checks.

    Quick caps distinct training and validation tasks and optimizer updates.
    Development uses the full selected groups; zero attempts means no task
    comparison. Recorded schedules must not drift with later preset changes.
    """

    model_config = ConfigDict(frozen=True)
    version: Literal[1, 2]
    advisory: RateWarning | None = Field(default=None, exclude_if=lambda v: v is None)
    profile: Profile
    train_groups: int | None = Field(gt=0)
    validation_groups: int | None = Field(gt=0)
    max_steps: int | None = Field(gt=0)
    eval_steps: int | None = Field(gt=0)
    attempts: int = Field(ge=0)

    @property
    def baseline(self) -> bool:
        """Require a pre-update validation only for new measured schedules."""
        return self.version == 2 and self.profile != "smoke" and self.attempts > 0

    @model_validator(mode="after")
    def check_schedule(self) -> Self:
        """Reject partial schedules without consulting current preset values."""
        if self.profile == "quick":
            if not (
                self.train_groups
                and self.validation_groups
                and self.max_steps
                and self.eval_steps
                and self.eval_steps <= self.max_steps
                and self.attempts
            ):
                raise ValueError(
                    "Quick requires group limits, updates, validation and attempts"
                )
        elif self.train_groups is not None or self.validation_groups is not None:
            raise ValueError("Only Quick limits task groups")
        elif self.profile == "development":
            if self.max_steps or (not self.attempts and self.eval_steps):
                raise ValueError("Invalid development schedule")
        elif not self.max_steps or not self.eval_steps or self.attempts != 1:
            raise ValueError("Invalid synthetic replay")
        return self

    def overrides(self, action: str) -> dict[str, object]:
        """Preserve the existing flat override fields alongside resolved limits."""
        return {**self.model_dump(), "action": action}


QUICK = EffectiveProfile(
    version=2,
    profile="quick",
    train_groups=16,
    validation_groups=8,
    max_steps=10,
    eval_steps=2,
    attempts=1,
)
SMOKE = EffectiveProfile(
    version=1,
    profile="smoke",
    train_groups=None,
    validation_groups=None,
    max_steps=10,
    eval_steps=2,
    attempts=1,
)


def resolve_profile(recipe: Recipe, profile: Profile) -> EffectiveProfile:
    """Resolve a new request, never an in-flight job or archived receipt."""
    if profile == "smoke":
        return SMOKE
    if profile == "quick":
        if not recipe.data.split.validation:
            raise ValueError("Quick requires a validation split")
        return QUICK.model_copy(update={"advisory": warning(recipe)})
    if profile != "development":
        raise ValueError("Unknown experiment profile")
    validation = bool(recipe.data.split.validation)
    return EffectiveProfile(
        version=2,
        advisory=warning(recipe),
        profile=profile,
        train_groups=None,
        validation_groups=None,
        max_steps=None,
        eval_steps=recipe.training.eval_steps if validation else None,
        attempts=3 if validation else 0,
    )
