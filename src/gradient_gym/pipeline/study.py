"""Materialize a diagnostic MBPP study without a scheduler or provider client."""

import re
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field

from gradient_gym.artifacts.storage import Row, digest, save
from gradient_gym.config.models.recipe import Recipe, load_recipe
from gradient_gym.config.profiles import resolve_profile
from gradient_gym.selection.policies import Policy, resolve, stored


class Study(BaseModel):
    """Freeze source identities and the independent random selection seed."""

    model_config = ConfigDict(extra="forbid", strict=True)
    spectrum_id: str
    model_revision: str
    data_revision: str
    benchmark_revision: str
    random_seed: int = Field(ge=0)
    training_seed: int = Field(ge=0)


def materialize(root: Path, template: Path, design: Study, destination: Path) -> Row:
    """Prepare three local recipes and an explicit no-spend review record."""
    cfg = load_recipe(template)
    if (
        cfg.execution.provider != "local"
        or cfg.training.selection.strategy != "full"
        or cfg.data.dataset != "training-agents-course/mbpp-teacher-traces"
    ):
        raise ValueError("Use the local full MBPP template")
    pinned = (design.model_revision, design.data_revision, design.benchmark_revision)
    if not all(re.fullmatch("[a-f0-9]{40}", sha) for sha in pinned):
        raise ValueError("Use immutable revisions")
    ranked = stored(root, design.spectrum_id)
    policy = Policy.model_validate(ranked["policy"])
    if (
        policy.strategy != "spectrum"
        or ranked["revision"] != design.model_revision
        or resolve(root, policy)["id"] != design.spectrum_id
    ):
        raise ValueError(
            "Require an unedited Spectrum selection at the pinned revision"
        )
    control = resolve(
        root,
        Policy(
            strategy="random",
            analysis_id=policy.analysis_id,
            match_selection_id=design.spectrum_id,
            seed=design.random_seed,
        ),
    )
    if ranked["trainable"] != control["trainable"] or control["mask"] == ranked["mask"]:
        raise ValueError("Control must be distinct with the same parameter budget")
    cfg.model.revision, cfg.data.revision, cfg.data.benchmark_revision = pinned
    cfg.experiment.seed = design.training_seed
    recipes = {}
    for arm, selection in (
        ("full", None),
        ("spectrum", {**ranked, "id": design.spectrum_id}),
        ("random", control),
    ):
        recipe = cfg.model_dump(mode="json")
        recipe["experiment"]["name"] = "mbpp-" + arm + "-sft"
        if selection:
            recipe["training"]["selection"] = {"strategy": "saved", **selection}
        recipes[arm] = Recipe.model_validate(recipe).model_dump(mode="json")
    report: Row = {
        "decision": "STOP before paid work: verify development scoring and sealed task replay",
        "design": design.model_dump(),
        "schedule": resolve_profile(cfg, "quick").model_dump(mode="json"),
        "control_id": control["id"],
        "overlap_tensors": len(set(ranked["names"]) & set(control["names"])),
        "parameters": {
            "full": ranked["total"],
            "spectrum": ranked["trainable"],
            "random": control["trainable"],
        },
        "recipes": {name: digest(content) for name, content in recipes.items()},
        "evidence": None,
        "billed_usd": None,
    }
    destination.mkdir(parents=True, exist_ok=False)
    for name, content in recipes.items():
        (destination / (name + ".yaml")).write_text(
            yaml.safe_dump(content, sort_keys=False), encoding="utf-8"
        )
    save(destination / "review.json", report)
    return report
