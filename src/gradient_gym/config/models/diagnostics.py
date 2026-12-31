"""Resolve the reviewed diagnostic allowlist without importing the trainer."""

from typing import Self

from pydantic import BaseModel, ConfigDict, model_validator

SCALARS = ("grad_norm", "clipping", "learning_rate")
PRESETS: dict[str, tuple[str, ...]] = {"off": (), "standard": SCALARS}
OPTIONS = SCALARS


class DiagnosticsConfig(BaseModel):
    """Choose observations independently of optimizer settings."""

    model_config = ConfigDict(extra="forbid", strict=True)
    mode: str = "standard"
    measurements: list[str] = []

    @property
    def enabled(self) -> tuple[str, ...]:
        """Resolve a preset or the explicit custom allowlist."""
        return PRESETS.get(self.mode, tuple(self.measurements))

    @model_validator(mode="after")
    def validate_policy(self) -> Self:
        """Reject unknown selections rather than silently collecting additional data."""
        keys = self.measurements
        if self.mode == "custom":
            if not keys or len(set(keys)) != len(keys) or not set(keys) <= set(OPTIONS):
                raise ValueError("Choose distinct supported measurements or select Off")
        elif self.mode not in PRESETS or keys:
            raise ValueError("Choose a supported diagnostics preset or Custom")
        return self

    def preview(self, steps: int | None) -> dict[str, object]:
        """Return effective capabilities for the training form."""
        return {"version": 1, "enabled": self.enabled, "steps": steps}
