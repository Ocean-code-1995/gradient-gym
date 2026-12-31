"""Scalar observations accepted from the remote event stream."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Observation(BaseModel):
    """Only recognized scalar fields may enter the local event stream."""

    model_config = ConfigDict(strict=True, allow_inf_nan=False, extra="forbid")
    version: Literal[1]
    id: int = Field(gt=0)
    run_id: str
    stage: Literal["probe", "training", "preflight"]
    time: str
    step: int | None = Field(None, ge=0)
    total: int | None = None
    loss: float | None = None
    eval_loss: float | None = None
    learning_rate: float | None = None
    clip_limit: float | None = None
    above_limit: float | None = Field(None, ge=0, le=1)
    grad_norm: float | None = None
    epoch: float | None = None
    train_samples_per_second: float | None = None
    device: str | None = None
    hardware: str | None = None
    precision: str | None = None
    detail: str | None = None
    kind: str | None = Field(None, pattern=r"^[a-z_]{1,48}$")
    category: Literal["setup", "training", "validation", "artifacts"] | None = None
    severity: Literal["info", "warning", "error"] | None = None
    duration_s: float | None = Field(None, ge=0)
    vram: int | None = None
