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
    assert args.eval_on_start is valid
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


def test_initial_validation_preserves_rng(tmp_path: Path) -> None:
    import random
    from types import SimpleNamespace

    import torch

    from gradient_gym.training.sft import callback

    class Layer(torch.nn.Linear):
        device = torch.device("cpu")

    model = Layer(2, 2)
    hook = callback(tmp_path)
    hook.on_train_begin(SimpleNamespace(eval_on_start=True), None, None, model=model)
    sample = random.random(), torch.randperm(12)
    model.eval()
    hook.on_evaluate(None, None, None)
    assert model.training and sample[0] == random.random()
    assert torch.equal(sample[1], torch.randperm(12))


@pytest.mark.parametrize("rate,factor", [(0.000099, None), (0.0001, 10), (0.001, 100)])
def test_rate_policy(rate: float, factor: int | None) -> None:
    recipe = load_recipe(Path("configs/experiments/mbpp-sft.yaml"))
    recipe.training.learning_rate = rate
    message = resolve_profile(recipe, "quick").advisory
    assert (message.multiplier if message else None) == factor
    recipe.training.optimizer = "adafactor"
    assert not resolve_profile(recipe, "development").advisory
