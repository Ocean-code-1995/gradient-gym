"""Method validation must not initialize a device or contact a provider."""

import subprocess
import sys
from pathlib import Path

import pytest

from gradient_gym.cli import main
from gradient_gym.config.models.recipe import load_recipe
from gradient_gym.pipeline.quotes import Request, review
from gradient_gym.training.registry import resolve_training_method


def test_lazy_resolution() -> None:
    subprocess.run(
        [
            sys.executable,
            "-c",
            """
import sys
from gradient_gym.config.models.recipe import Recipe
from gradient_gym.config.methods import METHOD_IDS
assert "gradient_gym.training.registry" not in sys.modules
from gradient_gym.training.registry import TRAINING_METHODS
assert METHOD_IDS == TRAINING_METHODS.keys()
from gradient_gym.training.registry import resolve_training_method
from gradient_gym.training.base import TrainingMethod
method = resolve_training_method('sft')
assert isinstance(method, TrainingMethod)
assert type(method).__name__ == 'SupervisedFineTuning'
assert not {'torch', 'trl', 'transformers', 'datasets', 'huggingface_hub'} & sys.modules.keys()
""",
        ],
        check=True,
        timeout=15,
    )


def test_unsupported_method_before_provider_access(tmp_path: Path) -> None:
    recipe = load_recipe(Path("configs/experiments/mbpp-hf.yaml"))
    request = Request(source=None, stage="training", recipe=recipe)
    request.recipe.training.method = "dpo"
    with pytest.raises(ValueError, match=r"training\.method.*dpo.*sft"):
        review(object(), tmp_path, request)  # type: ignore[arg-type]  # Deliberately no provider.
    with pytest.raises(ValueError, match=r"training\.method.*dpo.*sft"):
        resolve_training_method("dpo")
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("command", [["run"], ["jobs", "review"]])
def test_cli_rejects_method_before_loss(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    command: list[str],
) -> None:
    text = Path("configs/experiments/mbpp-hf.yaml").read_text()
    invalid = tmp_path / "bad.yaml"
    invalid.write_text(text.replace("method: sft", "method: dpo"))
    monkeypatch.setattr(sys, "argv", ["gradient-gym", *command, str(invalid)])
    with pytest.raises(SystemExit) as exc:
        main.main()
    assert exc.value.code == 2
    error = capsys.readouterr().err
    assert "training.method" in error and "dpo" in error and "sft" in error
    assert "training.loss" not in error
