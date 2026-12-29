from pathlib import Path

import pytest

from gradient_gym.artifacts import ExperimentWriter
from gradient_gym.artifacts.layout import file
from gradient_gym.artifacts.storage import candidate_digest, save
from gradient_gym.config.models.recipe import load_recipe
from gradient_gym.models.checkpoints import starting_weights
from gradient_gym.pipeline.lineage import continuation


def test_child(tmp_path: Path) -> None:
    recipe = load_recipe(Path("configs/experiments/mbpp-sft.yaml"))
    recipe.model.revision = "a" * 40
    with ExperimentWriter("example", root_dir=tmp_path) as w:
        dest = file(w.path, "candidate")
        save(dest / "w.safetensors", {})
        save(
            file(w.path, "training.json"),
            {"weight_update": True, "candidate_digest": candidate_digest(dest)},
        )
        save(file(w.path, "resolved.json"), recipe.model_dump())
    child = continuation(tmp_path, w.run_id)
    assert starting_weights(tmp_path, child.model) == dest
    save(dest / "w.safetensors", {"changed": 1})
    with pytest.raises(ValueError):
        starting_weights(tmp_path, child.model)
