"""Shared training entry point for local and remote workers."""

from pathlib import Path

from gradient_gym.artifacts.layout import file
from gradient_gym.artifacts.storage import read
from gradient_gym.config.models.recipe import Recipe
from gradient_gym.training.base import RunContext, TrainingResult
from gradient_gym.training.registry import resolve_training_stage


def run_training(
    path: Path, quick: bool, *, worker_cuda: bool = False
) -> TrainingResult:
    """Run the method pinned by preparation, preserving worker placement policy."""
    recipe = Recipe.model_validate(read(file(path, "resolved.json")))
    context = RunContext(path, recipe, quick, worker_cuda=worker_cuda)
    stage = resolve_training_stage(recipe.training.method)
    return stage.train(context)
