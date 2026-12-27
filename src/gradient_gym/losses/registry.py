"""Validate training objectives at recipe load time, before GPU allocation.

The registry selects no custom loss implementation. SupervisedFineTuning
configures TRL's native negative log likelihood; preprocessing marks which
assistant tokens contribute to that objective.
"""

SUPPORTED = {("sft", "trl", "nll", "assistant_only")}


def validate_loss(method: str, provider: str, name: str, targets: str) -> None:
    """Reject incompatible method, provider, loss and target combinations.

    For sft + trl/nll + assistant_only, a supervised next token contributes
    -log p(token | preceding tokens). Labels of -100 are ignored. TRL owns
    the causal shift and reduction, not this configuration check.

    Raises:
        ValueError: If the exact combination is not supported.
    """
    if (method, provider, name, targets) not in SUPPORTED:
        raise ValueError(
            f"training.loss: {provider}/{name} ({targets}) incompatible with {method}; use sft + trl/nll + assistant_only"
        )
