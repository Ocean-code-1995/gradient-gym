"""Persist validated drafts independently of submissions and sealed evidence."""

import json
import uuid
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from gradient_gym.artifacts.layout import component, exclusive, file, locate
from gradient_gym.artifacts.storage import Row, read, redact, save
from gradient_gym.artifacts.writer import validate_identity
from gradient_gym.config.models.recipe import Profile, Recipe
from gradient_gym.pipeline.builder import preview
from gradient_gym.selection.policies import Policy


class Draft(BaseModel):
    """Require the last observed version for updates and deletion."""

    model_config = ConfigDict(strict=True, extra="forbid")
    version: Literal[1] = 1
    id: str = Field(default_factory=lambda: uuid.uuid4().hex, pattern="^[a-f0-9]{32}$")
    generation: int = Field(default=0, ge=0)
    recipe: Recipe
    profile: Profile


def drafts(root: Path) -> list[Row]:
    """List validated drafts only in the selected workspace."""
    base = component(root, ".drafts")
    return [
        Draft.model_validate(read(component(base, p.name))).model_dump()
        for p in base.glob("*.json")
    ]


def persist(root: Path, draft: Draft, discard: bool = False) -> Row:
    """Reject conflicting writes, credentials and nonportable output overrides."""
    data = draft.model_dump()
    if draft.recipe.training.selection.strategy == "saved":
        Policy.model_validate(draft.recipe.training.selection.policy)
    if (
        "://" in json.dumps(data)
        or redact(data) != data
        or draft.recipe.artifacts.output_dir is not None
    ):
        raise ValueError("Remove secrets and filesystem destinations")
    with exclusive(root):
        path = component(root, ".drafts/" + draft.id + ".json")
        current = read(path)["generation"] if path.exists() else 0
        if current != draft.generation:
            raise ValueError("Draft changed; reload before editing")
        if discard:
            path.unlink()
            return data
        exp = draft.recipe.experiment
        validate_identity(root, exp.name, exp.run_name or "training")
        preview(draft.recipe, draft.profile)
        data["generation"] += 1
        save(path, data)
    return data


def source(root: Path, key: str) -> Draft:
    """Copy original effective inputs, never the resulting checkpoint."""
    path = locate(key, root)
    req = read(component(path, "request.json"))
    resolved = file(path, "resolved.json")
    recipe = Recipe.model_validate(
        read(resolved) if resolved.exists() else req["recipe"]
    )
    return Draft(recipe=recipe, profile=req["profile"])


def duplicate(root: Path, key: str) -> Draft:
    """Reset output destinations before editing a copy."""
    item = source(root, key)
    recipe = item.recipe
    recipe.experiment.copied_from = key
    recipe.experiment.run_name = "Copy · " + key[:8]
    recipe.artifacts.output_dir = None
    recipe.artifacts.checkpoint_name = None
    if recipe.artifacts.model:
        recipe.artifacts.model.repository = "YOUR_USERNAME/choose-new-output"
    return item


def differences(root: Path, draft: Draft) -> Row:
    """Compare normalized inputs and effective schedules, not human labels."""
    key = draft.recipe.experiment.copied_from
    if not key:
        return {}
    original = source(root, key)

    def flatten(data: Row, prefix: str = "") -> Row:
        result: Row = {}
        for name, value in data.items():
            path = prefix + name
            if isinstance(value, dict):
                result.update(flatten(value, path + "."))
            elif (
                not path.startswith("training.selection.shapes.")
                and path != "training.selection.names"
            ):
                result[path] = value
        return result

    def fields(item: Draft) -> Row:
        return flatten(
            {
                **item.recipe.model_dump(),
                "profile": item.profile,
                "effective": preview(item.recipe, item.profile),
            }
        )

    a, b = fields(original), fields(draft)
    return {
        k: [a.get(k, "—"), b.get(k, "—")]
        for k in sorted(a.keys() | b.keys())
        if a.get(k, "—") != b.get(k, "—")
    }
