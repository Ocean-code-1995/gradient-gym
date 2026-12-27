"""Pin the native trainer settings without loading weights or a tokenizer."""

from pathlib import Path

import pytest

from gradient_gym.config.models.recipe import load_recipe
from gradient_gym.config.profiles import resolve_profile
from gradient_gym.training.base import RunContext
from gradient_gym.training.sft import SupervisedFineTuning


@pytest.mark.parametrize(
    ("quick", "valid", "steps", "strategy", "interval"),
    [
        (True, True, 10, "steps", 2),
        (False, True, -1, "steps", 25),
        (False, False, -1, "no", None),
    ],
)
def test_sft_settings(
    tmp_path: Path,
    quick: bool,
    valid: bool,
    steps: int,
    strategy: str,
    interval: int | None,
) -> None:
    recipe = load_recipe(Path("configs/experiments/mbpp-sft.yaml"))
    if not valid:
        recipe.training.eval_steps = None
        recipe.data.split.train = 1.0
        recipe.data.split.validation = 0.0
    context = RunContext(
        tmp_path, recipe, resolve_profile(recipe, "quick" if quick else "development")
    )
    args = SupervisedFineTuning()._configure_sft(context, has_validation=valid)
    assert args.output_dir == str(tmp_path / "work")
    assert args.max_steps == steps
    assert args.eval_strategy == strategy
    assert args.eval_steps == interval
    assert args.assistant_only_loss and args.loss_type == "nll"
    assert args.learning_rate == recipe.training.learning_rate
    assert (
        args.gradient_accumulation_steps
        == recipe.training.batch.gradient_accumulation_steps
    )
    assert args.seed == recipe.experiment.seed
    assert args.save_strategy == "no"
    assert args.logging_steps == 1


def test_recorded_cadence(tmp_path: Path) -> None:
    recipe = load_recipe(Path("configs/experiments/mbpp-sft.yaml"))
    effective = resolve_profile(recipe, "quick").model_copy(update={"eval_steps": 3})
    context = RunContext(tmp_path, recipe, effective)
    assert (
        SupervisedFineTuning()._configure_sft(context, has_validation=True).eval_steps
        == 3
    )
