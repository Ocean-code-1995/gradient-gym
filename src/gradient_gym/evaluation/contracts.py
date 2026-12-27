"""Run-directory independent local benchmark inputs and observations."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from gradient_gym.artifacts.storage import Row

from .scoring import TaskTests


@dataclass(frozen=True)
class EvaluationTask:
    """A verified MBPP question with ordered, nonempty tests."""

    task_id: int
    text: str
    setup: str
    tests: TaskTests


@dataclass(frozen=True)
class EvaluationSettings:
    """Execution values bound to the complete on-disk protocol digest."""

    seed: int
    attempts: int
    image: str
    fingerprint: str


@dataclass(frozen=True)
class EvaluationContext:
    """One worker's model and base tokenizer, never an experiment path."""

    model: Any
    tokenizer: Any
    tasks: tuple[EvaluationTask, ...]
    tools: list[Row]
    role: Literal["base", "sft"]
    settings: EvaluationSettings
    check_cancel: Callable[[], None]


class Observation(BaseModel):
    """One local fractional test score, including failed attempts."""

    model_config = ConfigDict(
        strict=True, frozen=True, extra="forbid", allow_inf_nan=False
    )
    role: Literal["base", "sft"]
    task_id: int
    attempt: int = Field(ge=0)
    seed: int = Field(ge=0, lt=2**32)
    passed: int = Field(ge=0)
    total: int = Field(gt=0)
    score: float
    error: str
    seconds: float = Field(ge=0)
    protocol: str

    @model_validator(mode="after")
    def check_score(self) -> Self:
        """Reject inconsistent test counts and scores before publication."""
        if self.passed > self.total or self.score != self.passed / self.total:
            raise ValueError("Invalid fractional test score")
        return self
