"""Record observed lifecycle boundaries without inventing provider timestamps."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from time import monotonic
from typing import Literal

from .publication import emit


@contextmanager
def phase(
    path: Path,
    kind: str,
    category: Literal["setup", "training", "validation", "artifacts"] = "setup",
    stage: str = "training",
) -> Iterator[None]:
    """Time a worker operation and retain only its safe label on failure."""
    if not (path / "manifest.json").exists():
        # Standalone preparation has no run journal.
        yield
        return
    start = monotonic()
    emit(path, stage, kind=kind + "_started", category=category, severity="info")
    try:
        yield
    except Exception:
        emit(
            path,
            stage,
            kind=kind + "_failed",
            category=category,
            severity="error",
            duration_s=monotonic() - start,
        )
        raise
    emit(
        path,
        stage,
        kind=kind + "_completed",
        category=category,
        severity="info",
        duration_s=monotonic() - start,
    )
