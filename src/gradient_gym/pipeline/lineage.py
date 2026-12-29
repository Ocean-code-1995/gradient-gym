"""Build a new local draft from a verified trained checkpoint."""

from pathlib import Path

from gradient_gym.config.models.recipe import Recipe
from gradient_gym.models.checkpoints import verified_parent


def continuation(root: Path, key: str) -> Recipe:
    """Reset optimizer state, selections and destinations, preserving parent identity."""
    _, cfg, expected = verified_parent(root, key)
    cfg["model"]["parent"] = {"run_id": key, "digest": expected}
    cfg["training"]["selection"] = {"strategy": "full"}
    cfg.update(
        execution={"provider": "local", "device": "auto", "require_gpu": True},
        evaluation=None,
        artifacts={},
    )
    cfg["experiment"]["run_name"] = "Continue SFT · " + key[:8]
    return Recipe.model_validate(cfg)
