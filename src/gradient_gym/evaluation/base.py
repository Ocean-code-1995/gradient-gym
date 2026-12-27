"""Structural interface for a single benchmark and model."""

from collections.abc import Iterator
from typing import Protocol

from .contracts import EvaluationContext, Observation


class Evaluator(Protocol):
    """Stream one observation per requested task and attempt."""

    def evaluate(self, context: EvaluationContext) -> Iterator[Observation]:
        """Yield attempts without accessing experiment storage."""
        ...
