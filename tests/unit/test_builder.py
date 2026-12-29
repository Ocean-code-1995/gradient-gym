from pathlib import Path

import pytest

from gradient_gym.config.models.recipe import load_recipe
from gradient_gym.pipeline.builder import preview


def test_builder_preview() -> None:
    recipe = load_recipe(Path("configs/experiments/mbpp-sft.yaml"))
    result = preview(recipe, "quick")
    assert result["batch"] == 16
    assert result["schedule"]["max_steps"] == 10
    assert "sft · trl · nll · assistant_only" in result["choices"]
    recipe.data.split.validation = 0
    with pytest.raises(ValueError):
        preview(recipe, "quick")
