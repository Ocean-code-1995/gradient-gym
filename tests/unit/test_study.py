"""Validate study controls without weights, paid jobs or network access."""

from pathlib import Path

import pytest

from gradient_gym.artifacts.storage import Row
from gradient_gym.config.models.recipe import load_recipe
from gradient_gym.pipeline.study import Study, materialize
from gradient_gym.selection import policies


def test_study(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def fake(root: Path, key: str) -> Row:
        return {
            "identity": {
                "model": "Qwen/Qwen3-1.7B",
                "inventory": "fake",
                "revision": "a" * 40,
            },
            "modules": [
                {"name": str(i), "family": "q", "rank": i, "shape": [2, 2], "count": 4}
                for i in range(1, 29)
            ],
        }

    monkeypatch.setattr(policies, "reopen", fake)
    ranked = policies.resolve(
        tmp_path, policies.Policy(strategy="spectrum", analysis_id="b" * 64), True
    )
    design = Study(
        spectrum_id=ranked["id"],
        model_revision="a" * 40,
        data_revision="c" * 40,
        benchmark_revision="d" * 40,
        training_seed=42,
        random_seed=42,
    )
    template = Path("configs/experiments/mbpp-sft.yaml")
    result = materialize(tmp_path, template, design, tmp_path / "first")
    assert result == materialize(tmp_path, template, design, tmp_path / "again")
    assert result["parameters"] == {"full": 112, "spectrum": 28, "random": 28}
    assert result["evidence"] is None
    for name in result["recipes"]:
        recipe = load_recipe(tmp_path / "first" / (name + ".yaml"))
        assert recipe.experiment.seed == 42 and recipe.model.revision == "a" * 40
        assert recipe.execution.provider == "local"
    with pytest.raises(ValueError, match="revision"):
        materialize(
            tmp_path,
            template,
            design.model_copy(update={"model_revision": "e" * 40}),
            tmp_path / "bad",
        )
    with pytest.raises(FileExistsError):
        materialize(tmp_path, template, design, tmp_path / "first")
