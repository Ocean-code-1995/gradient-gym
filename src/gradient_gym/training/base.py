"""Typed contracts for one prepared training run."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from gradient_gym.config.models.recipe import Recipe
    from gradient_gym.config.profiles import EffectiveProfile


@dataclass(frozen=True)
class RunContext:
    """Supply one prepared run to the selected training method.

    Attributes:
        path: Run directory containing prepared inputs and receiving outputs.
        recipe: Resolved model, data and training settings.
        profile: Recorded limits and evaluation cadence for this run.
        worker_cuda: Whether a remote training worker must enforce CUDA.
    """

    path: Path
    recipe: Recipe
    profile: EffectiveProfile
    worker_cuda: bool = False


@dataclass(frozen=True)
class TrainingResult:
    """Run-local output paths before the coordinator applies retention."""

    model_dir: Path
    performance_path: Path


class TrainingMethod(ABC):
    """Define one training algorithm shared by local and remote workers.

    The worker resolves the method. The coordinator, not the algorithm,
    owns retention, remote upload and subsequent benchmark evaluation.
    """

    @abstractmethod
    def train(self, context: RunContext) -> TrainingResult:
        """Train from verified inputs and save a candidate after update checks.

        Args:
            context: Prepared run and effective settings for this worker.

        Returns:
            Paths to the saved model and performance record for the coordinator.
        """
