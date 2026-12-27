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
    """Hash relative paths and Python source text under the evaluation root.

    Even a docstring edit changes baseline compatibility. This does not
    prevent offline replay using an intact historical protocol and scores.
    """
    return digest(
        {
            p.relative_to(root).as_posix(): p.read_text(encoding="utf-8")
            for p in sorted(root.rglob("*.py"))
        }
    )


def benchmark_identity(config: Recipe, data: Row) -> Row:
    """Bind worker inputs to the same settings used by MBPP generation."""
    from .evaluators.mbpp import GENERATION, PROMPT_V1, TURNS

    return {
        "model": config.model.model_dump(),
        "ids": [p["task_id"] for p in data["tasks"]],
        "tasks": digest(data["tasks"]),
        "tools": digest(data["tools"]),
        "seed": config.experiment.seed,
        "tokenizer": config.model.revision,
        "prompt": digest(PROMPT_V1),
        "generation": dict(GENERATION),
        "turns": TURNS,
        "scoring_policy": SCORING_POLICY,
        "seed_policy": SEED_POLICY,
        "harness": evaluator_digest(Path(__file__).parent),
    }


def protocol(config: Recipe, data: Row, profile: EffectiveProfile) -> Row:
    """Build the shared protocol used for baseline reuse and paired scoring.

    Args:
        config: Resolved base revision, execution settings and experiment seed.
        data: Verified benchmark tasks and tools from preparation.
        profile: Effective profile and number of attempts per task.

    Returns:
        Role-independent settings and fingerprints, including device, image,
        generation policy and evaluator source. Candidate identity is separate.
    """
    import torch

    from gradient_gym.evaluation.sandbox import image_id
    from gradient_gym.execution.capabilities import describe
    from gradient_gym.execution.devices import select_device

    for problem in data["tasks"]:
        select_tests(problem)
    device = select_device(config.execution, torch)
    return {
        "profile": profile.profile,
        **benchmark_identity(config, data),
        "image": image_id(),
        "device": str(device),
        "hardware": describe(device, torch),
        "platform": platform.platform(),
        "attempts": profile.attempts,
        "versions": {
            p: version(p) for p in ("transformers", "torch", "trl", "datasets")
        },
    }
