"""Project executable choices without allocation."""

from gradient_gym.artifacts.storage import Row
from gradient_gym.config.methods import METHOD_IDS
from gradient_gym.config.models.recipe import Profile, Recipe
from gradient_gym.config.profiles import resolve_profile
from gradient_gym.execution.capabilities import remote_issues, supported_models
from gradient_gym.losses.registry import SUPPORTED


def preview(recipe: Recipe, profile: Profile, reference: Recipe | None = None) -> Row:
    """Expose registry objectives and effective settings for the builder."""
    deviations: list[str] = []
    if reference:
        for section in ("model", "training", "data"):
            expected = reference.model_dump()[section]
            current = recipe.model_dump()[section]
            deviations.extend(
                f"{section}.{field}"
                for field in current
                if field != "diagnostics" and current[field] != expected[field]
            )
        if recipe.experiment.seed != reference.experiment.seed:
            deviations.append("experiment.seed")
    return {
        "deviations": deviations,
        "diagnostics": recipe.training.diagnostics.preview(
            resolve_profile(recipe, profile).max_steps
        ),
        "version": 2,
        "models": supported_models(),
        "issues": remote_issues(recipe, profile)
        if recipe.execution.provider == "huggingface"
        else None,
        "pending": ["hardware", "credits", "destination"]
        if recipe.execution.provider == "huggingface"
        else [],
        "choices": [
            " · ".join(item) for item in sorted(SUPPORTED) if item[0] in METHOD_IDS
        ],
        "schedule": resolve_profile(recipe, profile).model_dump(),
        "batch": recipe.training.batch.per_device
        * recipe.training.batch.gradient_accumulation_steps,
    }
