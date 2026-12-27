"""Identity of a local evaluation, independent of the model role."""

import platform
from importlib.metadata import version
from pathlib import Path

from gradient_gym.artifacts.storage import Row, digest
from gradient_gym.config.models.recipe import Recipe
from gradient_gym.config.profiles import EffectiveProfile

from .scoring import SCORING_POLICY, select_tests
from .seeds import SEED_POLICY


def evaluator_digest(root: Path) -> str:
    """Hash relative paths and sources, including nested evaluation helpers."""
    return digest(
        {
            p.relative_to(root).as_posix(): p.read_text(encoding="utf-8")
            for p in sorted(root.rglob("*.py"))
        }
    )


def protocol(config: Recipe, data: Row, profile: EffectiveProfile) -> Row:
    """Fingerprint all shared comparison inputs, including tool runtime."""
    import torch

    from gradient_gym.evaluation.harness import GENERATION, PROMPT_V1, TURNS
    from gradient_gym.evaluation.sandbox import image_id
    from gradient_gym.execution.capabilities import describe
    from gradient_gym.execution.devices import select_device

    for problem in data["tasks"]:
        select_tests(problem)
    device = select_device(config.execution, torch)
    return {
        "profile": profile.profile,
        "model": config.model.model_dump(),
        "ids": [p["task_id"] for p in data["tasks"]],
        "tasks": digest(data["tasks"]),
        "tools": digest(data["tools"]),
        "seed": config.experiment.seed,
        "image": image_id(),
        "tokenizer": config.model.revision,
        "device": str(device),
        "hardware": describe(device, torch),
        "platform": platform.platform(),
        "attempts": profile.attempts,
        "prompt": digest(PROMPT_V1),
        "generation": GENERATION,
        "turns": TURNS,
        "versions": {
            p: version(p) for p in ("transformers", "torch", "trl", "datasets")
        },
        "scoring_policy": SCORING_POLICY,
        "seed_policy": SEED_POLICY,
        "harness": evaluator_digest(Path(__file__).parent),
    }
