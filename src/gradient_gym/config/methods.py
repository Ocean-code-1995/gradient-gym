"""Supported recipe identifiers without importing runtime training code."""

METHOD_IDS = frozenset({"sft"})


def validate_training_method(method: str) -> None:
    """Raise ValueError before loss selection or allocation for unknown methods."""
    if method not in METHOD_IDS:
        choices = ", ".join(sorted(METHOD_IDS))
        raise ValueError(
            f"training.method: unsupported {method!r}; choose from: {choices}"
        )
