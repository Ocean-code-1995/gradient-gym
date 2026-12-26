"""Typed contracts for one prepared training run."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from gradient_gym.config.models.recipe import Recipe


@dataclass(frozen=True)
class RunContext:
    """Pinned inputs and worker placement, independent of trainer configuration."""

    path: Path
    recipe: Recipe
    quick: bool
    worker_cuda: bool = False


@dataclass(frozen=True)
class TrainingResult:
    """Run-local output paths before the coordinator applies retention."""

    model_dir: Path
    performance_path: Path


class TrainingStage(ABC):
    """One optimization stage, independent of launch provider."""

    @abstractmethod
    def train(self, context: RunContext) -> TrainingResult:
        """Train on verified inputs and return saved outputs after update checks."""
