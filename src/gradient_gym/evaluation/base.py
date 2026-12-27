"""Structural interface for a single benchmark and model."""

from collections.abc import Iterator
from typing import Protocol

from .contracts import EvaluationContext, Observation


class Evaluator(Protocol):
    """Define execution for one benchmark and one model at a time.

    Preserve task and attempt identity so the same attempts can be paired
    across checkpoints. The worker records progress and results; statistical
    comparison operates on those recorded scores.
    """

    def evaluate(self, context: EvaluationContext) -> Iterator[Observation]:
        """Execute the benchmark without accessing experiment storage.

        Args:
            context: Model runtime, verified tasks, tools, protocol settings
                and the worker's cancellation callback.

        Yields:
            One observation per completed task attempt, including measured
            failures. Consumers match identities rather than iteration order.

        Raises:
            InterruptedError: If the worker signals cancellation.
        """
        ...
