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
    """Carry prepared inputs from DataPipeline to the experiment adapter.

    Attributes:
        recipe: Resolved revisions shared by downstream workers.
        payload: Raw conversations and encoded partitions for SFT, plus
            original tasks and tool definitions for evaluation.
        report: Source, template and payload digests alongside split counts
            and token diagnostics. The prepared hash covers the payload.
    """

    recipe: Recipe
    payload: Row
    report: Row
