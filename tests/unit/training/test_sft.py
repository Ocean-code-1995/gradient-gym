"""Pin the native trainer settings without loading weights or a tokenizer."""

from pathlib import Path
from types import SimpleNamespace

import pytest

from gradient_gym.config.models.recipe import load_recipe
from gradient_gym.training import sft


@pytest.mark.parametrize(
    ("quick", "valid", "steps", "strategy", "interval"),
    [
        (True, True, 10, "steps", 2),
        (False, True, -1, "steps", 25),
        (False, False, -1, "no", None),
    ],
)
def test_sft_settings(tmp_path, monkeypatch, quick, valid, steps, strategy, interval):
    import trl

    recipe = load_recipe(Path("configs/experiments/mbpp-sft.yaml"))
    if not valid:
        recipe.training.eval_steps = None
        recipe.data.split.train = 1.0
        recipe.data.split.validation = 0.0
    monkeypatch.setattr(
        trl, "SFTTrainer", lambda **kw: SimpleNamespace(data_collator=None, **kw)
    )
    monkeypatch.setattr(sft, "check_parity", lambda *_: None)
    rows = {
        "train": [{"text": "stub"}],
        "validation": [{"text": "validation"}] if valid else [],
    }
    data = {"raw": rows, "partitions": rows}
    args = sft.trainer_for(tmp_path, recipe, quick, None, None, data).args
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
