"""In-memory preparation results; no experiment directory required."""

from dataclasses import dataclass

from gradient_gym.artifacts.storage import Row
from gradient_gym.config.models.recipe import Recipe


@dataclass(frozen=True)
class ResolvedSource:
    """Loaded traces and a private recipe with resolved revisions."""

    recipe: Recipe
    rows: list[Row]


@dataclass(frozen=True)
class ValidationReport:
    """Row diagnostics and provisional assignments for leakage checks."""

    manifest: Row

    def require_valid(self) -> None:
        """Refuse to silently discard malformed examples."""
        errors = self.manifest["rejected"]
        if errors:
            raise ValueError(f"{len(errors)} invalid rows: {errors[:3]}")


@dataclass(frozen=True)
class DatasetSplits:
    """Validated partitions for one source and effective profile."""

    source: ResolvedSource
    report: ValidationReport
    assignments: dict[str, list[int]]


@dataclass(frozen=True)
class PreparedDataset:
    """Resolved configuration, training/evaluation payload and quality metrics."""

    recipe: Recipe
    payload: Row
    report: Row
