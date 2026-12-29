"""Check isolated, versioned workspace drafts."""

from pathlib import Path

import pytest

from gradient_gym.config.models.recipe import load_recipe
from gradient_gym.pipeline.drafts import Draft, drafts, persist


def test_drafts(tmp_path: Path) -> None:
    """Conflicts never overwrite changes in another window."""
    draft = Draft(
        recipe=load_recipe(Path("configs/experiments/mbpp-sft.yaml")), profile="quick"
    )
    saved = Draft.model_validate(persist(tmp_path, draft))
    assert drafts(tmp_path) == [saved.model_dump()]
    assert not drafts(tmp_path / "other")
    with pytest.raises(ValueError, match="changed"):
        persist(tmp_path, draft)
    persist(tmp_path, saved, True)
    assert not drafts(tmp_path)
    draft.recipe.experiment.name = "https://example.org/?signature=secret"
    with pytest.raises(ValueError, match="secrets"):
        persist(tmp_path, draft)


def test_copy_inputs(tmp_path: Path) -> None:
    """A private destination never transfers to the next experiment."""
    from gradient_gym.artifacts.storage import save
    from gradient_gym.artifacts.writer import ExperimentWriter
    from gradient_gym.pipeline.drafts import differences, duplicate

    writer = ExperimentWriter("mbpp", root_dir=tmp_path)
    cfg = load_recipe(Path("configs/experiments/mbpp-hf.yaml"))
    save(writer.path / "request.json", {"recipe": cfg.model_dump(), "profile": "quick"})
    copy = duplicate(tmp_path, writer.run_id)
    assert copy.recipe.artifacts.model
    assert copy.recipe.artifacts.model.repository.endswith("choose-new-output")
    copy.recipe.training.batch.gradient_accumulation_steps += 1
    diff = differences(tmp_path, copy)
    assert "effective.batch" in diff and "artifacts.model.repository" in diff
