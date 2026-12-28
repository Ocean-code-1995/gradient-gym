"""Strict, bounded settings for post-hoc CPU analyses, never trainer options."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Draws = Annotated[int, Field(ge=1000, le=20000)]


class Options(BaseModel):
    """Reject typos and nonfinite statistical settings."""

    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Bootstrap(Options):
    """Resample paired differences at the original task count."""

    enabled: bool = True
    confidence_level: float = Field(default=0.95, ge=0.8, le=0.99)
    n_resamples: Draws = 5000


class Subsampling(Options):
    """Measure sensitivity to distinct task subsets, not confidence limits."""

    enabled: bool = True
    fractions: list[Annotated[float, Field(gt=0, lt=1)]] = Field(
        default=[0.2, 0.4, 0.6, 0.8], min_length=1, max_length=8
    )
    n_resamples: Draws = 5000
    replacement: Literal[False] = False

    @field_validator("fractions")
    @classmethod
    def ordered(cls, values: list[float]) -> list[float]:
        """Require increasing, unique subset fractions."""
        if sorted(set(values)) != values:
            raise ValueError("Use increasing unique fractions")
        return values


class Permutation(Options):
    """Two-sided Monte Carlo paired label swaps."""

    enabled: bool = True
    n_permutations: Draws = 10000


class Sign(Options):
    """Compare counts of improved and regressed tasks after excluding ties."""

    enabled: bool = True
    alternative: Literal["two-sided"] = "two-sided"


class Statistics(Options):
    """Specify a reproducible exploratory analysis, separate from the original protocol."""

    seed: int = Field(default=42, ge=0, le=2**32 - 1)
    significance_level: float = Field(default=0.05, gt=0, lt=1)
    minimum_effect_pp: float = Field(default=2, ge=0, le=100)
    bootstrap: Bootstrap = Bootstrap()
    subsampling: Subsampling = Subsampling()
    permutation_test: Permutation = Permutation()
    sign_test: Sign = Sign()


class AnalysisConfig(Options):
    """Wrap the standalone YAML document for CLI and dashboard use."""

    statistics: Statistics
