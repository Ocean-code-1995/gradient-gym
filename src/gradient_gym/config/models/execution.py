"""Hardware requests, independent of the installed tensor backend."""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Stage(BaseModel):
    """One explicitly selected machine."""

    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)
    provider: Literal["local", "huggingface"] | None = None
    hardware: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{0,62}$")
    timeout: str = Field(pattern=r"^[1-9][0-9]{0,2}[mh]$")

    @property
    def minutes(self) -> int:
        return int(self.timeout[:-1]) * (60 if self.timeout.endswith("h") else 1)


class Budget(BaseModel):
    """Per-attempt timeout exposure in USD, not a provider billing limit."""

    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)
    max_estimated_cost_usd: float = Field(gt=0, allow_inf_nan=False)


class Execution(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    provider: Literal["local", "huggingface"] = "local"
    device: Literal["auto", "cuda", "mps", "cpu"] = "auto"
    require_gpu: bool = True
    training: Stage | None = None
    evaluation: Stage | None = None
    budget: Budget | None = None

    @model_validator(mode="after")
    def check_device(self) -> Self:
        if self.device == "cpu" and self.require_gpu:
            raise ValueError("CPU requires explicit require_gpu: false")
        if self.provider == "huggingface" and self.device == "mps":
            raise ValueError("HF Jobs cannot use MPS. Select auto or cuda.")
        for stage in (self.training, self.evaluation):
            if stage and (stage.provider or self.provider) != self.provider:
                raise ValueError("Mixed providers are not enabled")
        if self.provider == "huggingface" and (
            not self.require_gpu or self.device == "cpu"
        ):
            raise ValueError("HF Jobs requires CUDA")
        if self.provider == "local" and (
            self.training or self.evaluation or self.budget
        ):
            raise ValueError("Local execution cannot use cloud hardware settings")
        return self
