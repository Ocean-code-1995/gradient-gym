"""Resolve the reviewed diagnostic allowlist without importing the trainer."""

from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

SCALARS = ("grad_norm", "clipping", "learning_rate")
PRESETS: dict[str, tuple[str, ...]] = {"off": (), "standard": SCALARS}
REDUCTIONS = ("rms", "contribution", "maximum", "zeros")
OPTIONS: tuple[str, ...] = SCALARS + REDUCTIONS
PRESETS["detailed"] = OPTIONS
DISTRIBUTIONS = ("histogram", "percentiles")
OPTIONS += DISTRIBUTIONS
PRESETS["research"] = OPTIONS
UPDATES = ("update_rms", "relative_change")
OPTIONS += UPDATES
FAMILIES = ("q_proj", "k_proj", "v_proj", "o_proj", "up_proj", "gate_proj", "down_proj")


class DiagnosticsConfig(BaseModel):
    """Choose observations independently of optimizer settings."""

    model_config = ConfigDict(extra="forbid", strict=True)
    mode: str = "standard"
    measurements: list[str] = []
    interval: int = Field(default=10, ge=1, le=10000)
    updates: bool = False
    scope: list[str] = []

    @property
    def observe_updates(self) -> bool:
        """Enable snapshots only on explicit request."""
        return bool(set(self.enabled).intersection(UPDATES))

    @property
    def observe_gradients(self) -> bool:
        """Select the pre-clip hook only for gradient measurements."""
        return bool(set(self.enabled).intersection(REDUCTIONS + DISTRIBUTIONS))

    sample_scope: list[str] = []
    sample_size: int = Field(default=4096, ge=1, le=4096)
    sample_seed: int = Field(default=42, ge=0, le=2147483647)

    def samples(self, name: str) -> bool:
        """Sampling scope is independent of full-inventory reductions."""
        return not self.sample_scope or bool(
            set(name.split(".")).intersection(self.sample_scope)
        )

    @property
    def modules(self) -> bool:
        """Avoid monitor allocation for scalar-only selections."""
        return bool(set(self.enabled) - set(SCALARS))

    def scheduled(self, step: int, total: int) -> bool:
        """Deduplicate overlapping first, periodic and last updates."""
        return step > 0 and (step in (1, total) or step % self.interval == 0)

    @property
    def enabled(self) -> tuple[str, ...]:
        """Resolve a preset or the explicit custom allowlist."""
        if self.mode == "research" and self.updates:
            return OPTIONS
        return PRESETS.get(self.mode, tuple(self.measurements))

    @model_validator(mode="after")
    def validate_policy(self) -> Self:
        """Reject unknown selections rather than silently collecting additional data."""
        if self.updates and self.mode != "research":
            raise ValueError("Use individual update settings in Custom")
        keys = self.measurements
        if self.mode == "custom":
            if not keys or len(set(keys)) != len(keys) or not set(keys) <= set(OPTIONS):
                raise ValueError("Choose distinct supported measurements or select Off")
        elif self.mode not in PRESETS or keys:
            raise ValueError("Choose a supported diagnostics preset or Custom")
        if not set(self.sample_scope) <= set(FAMILIES) or (
            not set(self.enabled).intersection(DISTRIBUTIONS + UPDATES)
            and (
                self.sample_scope or self.sample_size != 4096 or self.sample_seed != 42
            )
        ):
            raise ValueError("Select a sampled measurement and valid module families")
        if not self.modules and self.interval != 10:
            raise ValueError("Only module measurements have an interval")
        if self.scope and (
            not self.modules
            or self.mode != "custom"
            or "contribution" in self.enabled
            or not set(self.scope) <= set(FAMILIES)
        ):
            raise ValueError(
                "Use all trainable tensors for contribution or deselect contribution"
            )
        return self

    def preview(self, steps: int | None) -> dict[str, object]:
        """Return effective capabilities for the training form."""
        count = None
        if steps and self.modules:
            count = (
                steps // self.interval
                + int(self.interval > 1)
                + int(steps > 1 and steps % self.interval != 0)
            )
        return {
            "version": 1,
            "enabled": self.enabled,
            "steps": steps,
            "captures": count,
        }
