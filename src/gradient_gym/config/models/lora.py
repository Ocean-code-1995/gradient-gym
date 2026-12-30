"""LoRA intent independent of the runtime training stack."""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Targets(BaseModel):
    """Select exact modules or expand projection families across blocks."""

    model_config = ConfigDict(extra="forbid", strict=True)
    paths: list[str] | None = None
    families: list[str] | None = None
    blocks: list[int] | Literal["all"] = "all"

    @model_validator(mode="after")
    def validate_targets(self) -> Self:
        """Reject ambiguous or duplicate target requests."""
        if (self.paths is None) == (self.families is None) or (
            self.paths is not None and self.blocks != "all"
        ):
            raise ValueError("Choose exact paths or families and blocks")
        for values in (self.paths, self.families, self.blocks):
            if isinstance(values, list) and (
                not values or len(set(values)) != len(values)
            ):
                raise ValueError("Choose at least one unique target; remove duplicates")
        return self


class LoRA(BaseModel):
    """Configure ordinary bias-free adapters with a shared rank."""

    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    strategy: Literal["lora"]
    rank: int = Field(gt=0)
    alpha: float = Field(gt=0)
    dropout: float = Field(ge=0, lt=1)
    bias: Literal["none"] = "none"
    targets: Targets
    fingerprint: str | None = Field(default=None, pattern="^[0-9a-f]{64}$")
