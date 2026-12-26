"""Cooperative cancellation at safe boundaries."""

from pathlib import Path


def check_cancel(path: Path) -> None:
    """Stop before starting another unit of work."""
    if (path / "cancel").exists():
        raise InterruptedError("Cancelled by operator")
