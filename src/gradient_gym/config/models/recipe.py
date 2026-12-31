"""Strict checkpoint-one recipe and effective run profiles."""

import math
import re
from pathlib import Path
from typing import Literal, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from gradient_gym.config.methods import validate_training_method
from gradient_gym.config.models.diagnostics import DiagnosticsConfig
from gradient_gym.config.models.execution import Execution
from gradient_gym.config.models.lora import LoRA
from gradient_gym.losses.registry import validate_loss

Profile = Literal["smoke", "quick", "development"]


class Contract(BaseModel):
    """Reject misspellings and nonfinite settings before expensive work."""

    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False)


class Experiment(Contract):
    """Stable experiment identity."""

    name: str
    copied_from: str | None = Field(default=None, pattern="^[a-f0-9]{32}$")
    run_name: str | None = None
    description: str = ""
    hypothesis: str = ""
    tags: list[str] = Field(default_factory=list)
    seed: int = Field(42, ge=0, lt=2**32)


class Parent(Contract):
    """Identify a verified training checkpoint within the output root."""

    run_id: str = Field(pattern="^[a-f0-9]{32}$")
    digest: str = Field(pattern="^[a-f0-9]{64}$")


class Model(Contract):
    """Checkpoint one supports Qwen3 instruct weights only."""

    name: Literal["Qwen/Qwen3-1.7B", "Qwen/Qwen3-0.6B"] = "Qwen/Qwen3-1.7B"
    revision: str = "main"
    parent: Parent | None = None
    enable_thinking: Literal[False] = False


class Split(Contract):
    """Allocate fractions of distinct task IDs, not individual trace rows.

    Training must be positive. Validation and test may be zero; actual counts
    depend on rounding and profile limits in grouped splitting.
    """

    strategy: Literal["grouped"] = "grouped"
    group_by: Literal["task_id"] = "task_id"
    train: float = Field(gt=0, le=1)
    validation: float = Field(ge=0, le=1)
    test: float = Field(ge=0, le=1)
    seed: int = 42

    @model_validator(mode="after")
    def ratios(self) -> Self:
        """Require fractions to sum to one within floating-point tolerance."""
        if not math.isclose(self.train + self.validation + self.test, 1):
            raise ValueError("Split ratios must sum to one")
        return self


class Data(Contract):
    """Course traces or an MBPP-compatible registered JSONL file."""

    dataset: str
    revision: str = "main"
    benchmark_revision: str = "main"
    source_split: Literal["train"] = "train"
    split: Split


class Batch(Contract):
    """Single-device microbatch and accumulation."""

    per_device: int = Field(1, gt=0)
    gradient_accumulation_steps: int = Field(16, gt=0)


class Scheduler(Contract):
    """Cosine decay with fractional warmup."""

    type: Literal["cosine"] = "cosine"
    warmup_ratio: float = Field(0.05, ge=0, lt=1)


class Selection(Contract):
    """Train every weight."""

    strategy: Literal["full"] = "full"


class SavedSelection(Contract):
    """Carry the exact reviewed mask into isolated workers."""

    strategy: Literal["saved"]
    id: str
    model: str
    revision: str
    names: list[str]
    shapes: dict[str, list[int]]
    policy: dict[str, object]
    mask: str
    trainable: int = Field(gt=0)
    total: int = Field(gt=0)


class Loss(Contract):
    """Resolved native objective."""

    provider: str
    name: str
    targets: str


class Training(Contract):
    """Specify SFT limits before applying profile overrides.

    Length is in tokens, batch size in examples per device and validation
    cadence in optimizer updates. Omit eval_steps for training-only data.
    """

    optimizer: Literal["adamw_torch", "adafactor"] = "adamw_torch"
    method: str
    selection: Selection | SavedSelection | LoRA
    loss: Loss
    max_length: int = Field(4096, ge=32, le=32768)
    epochs: int = Field(2, gt=0)
    diagnostics: DiagnosticsConfig = Field(
        default_factory=DiagnosticsConfig, exclude_if=lambda d: d == DiagnosticsConfig()
    )
    learning_rate: float = Field(1e-5, gt=0)
    scheduler: Scheduler = Scheduler(warmup_ratio=0.05)
    batch: Batch = Batch(per_device=1, gradient_accumulation_steps=16)
    eval_steps: int | None = Field(None, gt=0)

    @field_validator("method")
    @classmethod
    def registered_method(cls, method: str) -> str:
        """Reject unknown methods before checking their loss compatibility."""
        validate_training_method(method)
        return method

    @model_validator(mode="after")
    def objective(self) -> Self:
        """Check method, provider, loss and supervision targets as one combination."""
        validate_loss(
            self.method, self.loss.provider, self.loss.name, self.loss.targets
        )
        return self


class Retention(Contract):
    """Retention for generated files, never external sources."""

    checkpoints: bool = True
    prepared_dataset: bool = True
    raw_predictions: Literal[False] = False


class PrivateModel(Contract):
    """User-owned, pre-created, private output."""

    repository: str = Field(pattern=r"^[a-zA-Z0-9_-]+/[a-zA-Z0-9][-a-zA-Z0-9_.]{0,94}$")
    visibility: Literal["private"] = "private"


class Evaluation(Contract):
    """Never silently replace the development scorer."""

    protocol: Literal["hf_training_agents_fundamentals"]


class Artifacts(Contract):
    """Storage overrides for trusted CLI callers."""

    checkpoint_name: str | None = Field(default=None, min_length=1, max_length=100)
    output_dir: str | None = None
    model: PrivateModel | None = None
    save: Retention = Field(default_factory=Retention)


class Recipe(Contract):
    """Validate shared CLI and dashboard settings before resolving a profile.

    Optional course evaluation and private model destinations belong to remote
    execution. A valid recipe does not imply that the source has enough task
    groups or that a device is available.
    """

    artifacts: Artifacts = Field(default_factory=Artifacts)
    experiment: Experiment
    data: Data
    training: Training
    model: Model = Model()
    evaluation: Evaluation | None = None
    execution: Execution = Execution()

    @model_validator(mode="after")
    def schedule(self) -> Self:
        """Reject remote-only options locally and validation cadence without a holdout."""
        sel = self.training.selection
        if self.model.parent and (
            self.execution.provider != "local" or sel.strategy != "full"
        ):
            raise ValueError(
                "Checkpoint continuation requires local full SFT; prior masks are not transferable"
            )
        if isinstance(sel, LoRA) and (
            not re.fullmatch("[a-f0-9]{40}", self.model.revision)
            or self.training.method != "sft"
        ):
            raise ValueError("LoRA requires SFT and a pinned model revision")
        if isinstance(sel, SavedSelection):
            import hashlib
            import json

            expected = hashlib.sha256(
                json.dumps(
                    sel.model_dump(exclude={"id", "strategy"}),
                    sort_keys=True,
                    allow_nan=False,
                ).encode()
            ).hexdigest()
            if (
                sel.id != expected
                or sel.model != self.model.name
                or sel.revision != self.model.revision
                or set(sel.names) != sel.shapes.keys()
                or len(set(sel.names)) != len(sel.names)
            ):
                raise ValueError(
                    "Selection fingerprint or pinned model differs from review"
                )
        if self.execution.provider == "local" and (
            self.evaluation or self.artifacts.model
        ):
            raise ValueError(
                "Select Hugging Face Jobs for remote artifacts or course scoring"
            )
        if not self.data.split.validation and self.training.eval_steps:
            raise ValueError("Remove training.eval_steps when validation is zero")
        return self


def load_recipe(path: Path) -> Recipe:
    """Parse a safe YAML document."""
    return Recipe.model_validate(yaml.safe_load(path.read_text(encoding="utf8")))
