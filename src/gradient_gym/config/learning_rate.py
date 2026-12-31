"""Recipe-specific guidance, independent of provider and launch approval."""

from typing import Literal

from pydantic import ConfigDict

from .models.recipe import Contract, Recipe


class RateWarning(Contract):
    """Carry the exact reviewed rate and comparison into UI and CLI summaries."""

    model_config = ConfigDict(frozen=True)
    version: Literal[1] = 1
    value: float
    reference: float
    multiplier: float
    reason: str = "Large direct updates can damage pretrained weights."


def warning(recipe: Recipe) -> RateWarning | None:
    """Compare only MBPP AdamW direct weights, including every saved mask."""
    training = recipe.training
    rate = training.learning_rate
    if (
        recipe.model.name not in {"Qwen/Qwen3-0.6B", "Qwen/Qwen3-1.7B"}
        or recipe.data.dataset != "training-agents-course/mbpp-teacher-traces"
        or training.optimizer != "adamw_torch"
        or training.selection.strategy not in {"full", "saved"}
        or rate < 1e-4
    ):
        return None
    return RateWarning(value=rate, reference=1e-5, multiplier=rate / 1e-5)
