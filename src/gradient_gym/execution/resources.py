"""Portable host samples, grouped by provider replica and GPU."""

from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

CADENCE = 5


class Memory(BaseModel):
    """Report provider bytes, not framework allocator measurements."""

    model_config = ConfigDict(strict=True, allow_inf_nan=False, extra="forbid")
    used: int = Field(ge=0)
    total: int = Field(gt=0)

    @model_validator(mode="after")
    def check_capacity(self) -> Self:
        """Reject invalid percentages rather than clipping the chart."""
        if self.used > self.total:
            raise ValueError("Memory used exceeds capacity")
        return self


class GPU(Memory):
    """Associate a device with its host observation."""

    device: str = Field(pattern=r"^[a-zA-Z0-9_.:-]{1,100}$")
    utilization: float = Field(ge=0, le=100)


class ResourceSample(BaseModel):
    """Keep one timestamp in UTC epoch seconds per replica, including host-only readings."""

    model_config = ConfigDict(strict=True, allow_inf_nan=False, extra="forbid")
    at: float = Field(gt=0)
    replica: str = Field(pattern=r"^[a-zA-Z0-9_.:-]{1,100}$")
    cpu: float = Field(ge=0, le=100)
    ram: Memory
    gpus: list[GPU]
