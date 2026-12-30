"""Identify hardware and report static Jobs restrictions before live preflight."""

import platform
import subprocess
from typing import Any, TypedDict, get_args

from gradient_gym.config import child_environment
from gradient_gym.config.models.recipe import Model, Profile, Recipe
from gradient_gym.data.loaders.mbpp import COURSE


class Issue(TypedDict):
    """Describe one static restriction without implying hardware availability."""

    field: str
    code: str
    reason: str
    remedy: str


def remote_issues(cfg: Recipe, profile: Profile) -> dict[str, list[Issue]]:
    """Check HF Jobs inputs separately from the pinned course scoring protocol."""
    common: list[Issue] = []
    if cfg.model.parent:
        common.append(
            Issue(
                field="model.parent",
                code="parent",
                reason="Checkpoint continuation is local only.",
                remedy="Use local full SFT.",
            )
        )
    if cfg.data.dataset != COURSE:
        common.append(
            Issue(
                field="data.dataset",
                code="dataset",
                reason="Workers cannot read local JSONL.",
                remedy="Choose MBPP teacher traces or stay local.",
            )
        )
    if cfg.data.split.test:
        common.append(
            Issue(
                field="data.split.test",
                code="split",
                reason="Remote MBPP uses an external test set.",
                remedy="Reserve no local test groups.",
            )
        )
    training = common.copy()
    if (
        cfg.training.selection.strategy == "lora"
        and not cfg.training.selection.fingerprint
    ):
        training.append(
            Issue(
                field="training.selection",
                code="lora",
                reason="Unreviewed adapters",
                remedy="Apply placement in Model",
            )
        )
    if profile == "smoke":
        training.append(
            Issue(
                field="profile",
                code="smoke",
                reason="Smoke is local replay.",
                remedy="Choose Quick or Development.",
            )
        )
    if profile == "quick" and not cfg.data.split.validation:
        training.append(
            Issue(
                field="data.split.validation",
                code="validation",
                reason="Quick requires a validation split.",
                remedy="Enable validation.",
            )
        )
    if cfg.artifacts.save.prepared_dataset:
        training.append(
            Issue(
                field="artifacts.save.prepared_dataset",
                code="privacy",
                reason="Prepared traces stay on the worker.",
                remedy="Set artifacts.save.prepared_dataset: false.",
            )
        )
    if not cfg.artifacts.save.checkpoints:
        training.append(
            Issue(
                field="artifacts.save.checkpoints",
                code="output",
                reason="Remote weights require retention.",
                remedy="Enable private checkpoint retention.",
            )
        )
    evaluation = common.copy()
    if cfg.model.name != "Qwen/Qwen3-1.7B":
        evaluation.append(
            Issue(
                field="model.name",
                code="baseline",
                reason="Gradient Gym only supports the Qwen3-1.7B baseline for Fundamentals scoring.",
                remedy="Train without course evaluation.",
            )
        )
    if not cfg.evaluation or not cfg.execution.evaluation:
        evaluation.append(
            Issue(
                field="evaluation",
                code="protocol",
                reason="Course evaluation is not configured.",
                remedy="Select a verified training run and Fundamentals protocol.",
            )
        )
    return {"training": training, "evaluation": evaluation, "probe": common}


def supported_models() -> list[str]:
    """Expose the model allowlist to clients without scanning weights."""
    return list(get_args(Model.model_fields["name"].annotation))


def describe(device: Any, torch: Any) -> str:
    """Return a readable device description."""
    if device.type == "cuda":
        return torch.cuda.get_device_name(device)
    if device.type == "mps":
        try:
            return subprocess.check_output(
                ["/usr/sbin/sysctl", "-n", "machdep.cpu.brand_string"],
                env=child_environment(),
                text=True,
                stderr=subprocess.DEVNULL,
            ).strip()
        except (OSError, subprocess.CalledProcessError):
            return "Apple GPU (chip name unavailable)"
    return platform.machine()
