"""Persist and inspect prepared experiment artifacts."""

from pathlib import Path

from gradient_gym.artifacts.events.lifecycle import phase
from gradient_gym.artifacts.layout import file
from gradient_gym.artifacts.storage import Row, read, save
from gradient_gym.config.models.recipe import Recipe
from gradient_gym.config.profiles import EffectiveProfile
from gradient_gym.data.inspection import sample_examples
from gradient_gym.data.pipeline import DataPipeline
from gradient_gym.data.prepared import verified


def prepare(
    path: Path,
    recipe: Recipe,
    profile: EffectiveProfile,
    validate_only: bool = False,
    *,
    reviewed_groups: int | None = None,
) -> Row:
    """Persist DataPipeline outputs for local and remote training workers.

    Write the resolved recipe and validation report before enforcing row
    acceptance. Validation-only requests stop before tokenizer allocation.

    Returns:
        Split diagnostics for validation alone, otherwise the full quality
        report accompanying the prepared payload.
    """
    pipeline = DataPipeline(recipe, profile, reviewed_groups=reviewed_groups)
    with phase(path, "dataset_loading", stage="preflight"):
        source = pipeline.load()
    save(file(path, "resolved.json"), source.recipe.model_dump())
    validation = pipeline.validate(source)
    save(file(path, "split-manifest.json"), validation.manifest)
    with phase(path, "dataset_split", stage="preflight"):
        splits = pipeline.split(source, validation)
    if validate_only:
        return validation.manifest
    with phase(path, "tokenization", stage="preflight"):
        prepared = pipeline.prepare(splits)
    report = prepared.report
    save(file(path, "prepared.json"), prepared.payload)
    save(file(path, "dataset-report.json"), report)
    save(
        path / "data/fingerprints.json",
        {k: report[k] for k in ("source_hash", "template", "prepared_hash")},
    )
    save(path / "data/dataset.json", prepared.recipe.data.model_dump())
    return report


def inspect(path: Path, sample: int) -> list[Row]:
    """Sample only the display, never validation coverage."""
    from transformers import AutoTokenizer

    config = Recipe.model_validate(read(file(path, "resolved.json")))
    payload = verified(path)
    tokenizer = AutoTokenizer.from_pretrained(
        config.model.name, revision=config.model.revision, local_files_only=True
    )
    return sample_examples(payload, tokenizer, config.experiment.seed, sample)
