"""Project executable choices without allocation."""

from gradient_gym.artifacts.storage import Row
from gradient_gym.config.methods import METHOD_IDS
from gradient_gym.config.models.recipe import Profile, Recipe
from gradient_gym.config.profiles import resolve_profile
from gradient_gym.losses.registry import SUPPORTED


def preview(recipe: Recipe, profile: Profile) -> Row:
    """Expose registry objectives and effective settings for the builder."""
    return {
        "version": 1,
        "choices": [
            " · ".join(item) for item in sorted(SUPPORTED) if item[0] in METHOD_IDS
        ],
        "schedule": resolve_profile(recipe, profile).model_dump(),
        "batch": recipe.training.batch.per_device
        * recipe.training.batch.gradient_accumulation_steps,
    }
