"""Supported method / loss / target combinations."""

SUPPORTED = {("sft", "trl", "nll", "assistant_only")}


def validate_loss(method: str, provider: str, name: str, targets: str) -> None:
    """Fail before loading data for unsupported recipes."""
    if (method, provider, name, targets) not in SUPPORTED:
        raise ValueError(
            f"training.loss: {provider}/{name} ({targets}) incompatible with {method}; use sft + trl/nll + assistant_only"
        )
