"""Validate durable Jobs receipts against the approved schedule before import."""

import hashlib
from typing import Any, Literal

from pydantic import Field

from gradient_gym.artifacts.events.observation import Observation
from gradient_gym.config.models.recipe import Contract
from gradient_gym.config.profiles import EffectiveProfile


class ReceiptError(ValueError):
    """Safe diagnostic for an incompatible remote contract."""


class Performance(Contract):
    """Optimizer updates, elapsed seconds, parameter count and optional measurements."""

    steps: int = Field(gt=0)
    seconds: float = Field(ge=0)
    parameters: int = Field(gt=0)
    weight_update: bool
    candidate_digest: str | None = None
    save_seconds: float | None = Field(None, ge=0)
    throughput_samples_per_second: float | None = Field(None, ge=0)
    loss: float | None = None
    peak_bytes: int | None = Field(None, ge=0)


class Receipt(Contract):
    """Versioned envelope shared by all three worker entry points."""

    version: Literal[1]
    key: str
    events: list[Observation]


class DeviceReceipt(Receipt):
    """CUDA placement evidence from the locked training environment."""

    probe: dict[str, str]
    trl: str | None = None
    cuda: str | None = None


class ProbeReceipt(DeviceReceipt):
    """Report worker placement without claiming a training update."""

    stage: Literal["probe"]


class EvaluationReceipt(Receipt):
    """Carry official command and aggregate logs, not local training events."""

    stage: Literal["evaluation"]
    command: list[str]
    logs: list[str]


class TrainingReceipt(DeviceReceipt):
    """Bind model files and the uploaded revision to an approved training run.

    The effective profile fixes the expected update count and validation
    cadence. Missing optional performance measurements do not imply zero.
    """

    stage: Literal["training"]
    effective: EffectiveProfile
    files: dict[str, str]
    revision: str
    metadata: dict[str, dict[str, Any]]

    def check_metrics(self) -> None:
        """Check one training loss per optimizer update and scheduled validation.

        When validation is enabled, require a final measurement even between
        scheduled steps. Count actual event fields, not projected table rows.
        """
        perf = Performance.model_validate(self.metadata["training/performance.json"])
        schedule = self.effective
        if not perf.weight_update or (
            schedule.max_steps and perf.steps != schedule.max_steps
        ):
            raise ReceiptError("Unverified weight update or wrong optimizer step count")
        losses: list[int] = []
        validations: list[int] = []
        for event in self.events:
            if event.stage == "training" and event.total not in (None, perf.steps):
                raise ReceiptError("Inconsistent training total")
            for field, steps in (("loss", losses), ("eval_loss", validations)):
                if field in event.model_fields_set:
                    if (
                        event.stage != "training"
                        or getattr(event, field) is None
                        or event.step is None
                    ):
                        raise ReceiptError("Missing or misplaced measurement")
                    if event.step == 0 and losses:
                        raise ReceiptError("Baseline must precede training")
                    steps.append(event.step)
        if len(losses) != perf.steps or any(
            step != i for i, step in enumerate(losses, 1)
        ):
            raise ReceiptError("Incomplete or duplicate training measurements")
        expected = (
            list(range(schedule.eval_steps, perf.steps + 1, schedule.eval_steps))
            if schedule.eval_steps
            else []
        )
        # SFT also evaluates the final update if not already observed.
        if schedule.attempts and (not expected or expected[-1] != perf.steps):
            expected.append(perf.steps)
        if schedule.baseline:
            expected.insert(0, 0)
        if validations != expected:
            raise ReceiptError(
                "Validation measurements differ from the approved schedule"
            )


def _legacy_profile(plan: dict[str, Any]) -> EffectiveProfile | None:
    """Recognize the pre-versioning bundle inventory at f9a3856, not current presets."""
    names = plan.get("bundle_files")
    if (
        not isinstance(names, list)
        or names[-2:] != ["job.json", "launch.py"]
        or hashlib.sha256(("\n".join(names[:-2]) + "\n").encode()).hexdigest()
        != "3f4476dafa80ddc94f65fb5557d0676ced41fbbc73bf7c19878da4718c3cd78e"
        or plan.get("course_sha")
        != "f252460c40be0232f70cbb84737aa8d7066d2ccc63fbae640cf001beab63d403"
        or "effective" in plan
    ):
        raise ReceiptError(
            "Unrecognized unversioned job; inspect the original private bundle"
        )
    if plan["stage"] != "training":
        return None
    if plan["profile"] == "quick" and type(plan.get("training_groups")) is int:
        return EffectiveProfile(
            version=1,
            profile="quick",
            train_groups=16,
            validation_groups=8,
            max_steps=10,
            eval_steps=2,
            attempts=1,
        )
    if plan["profile"] == "development":
        recipe = plan["recipe"]
        return EffectiveProfile(
            version=1,
            profile="development",
            train_groups=None,
            validation_groups=None,
            max_steps=None,
            eval_steps=recipe["training"]["eval_steps"],
            attempts=3 if recipe["data"]["split"]["validation"] else 0,
        )
    raise ReceiptError("Unrecognized legacy training profile; inspect the original job")


def validate_receipt(plan: dict[str, Any], data: dict[str, Any]) -> None:
    """Check worker evidence against the original stage and request key.

    For training, compare the recorded schedule before validating measurements.
    Legacy normalization is in memory only; never rewrite the source receipt.

    Raises:
        ReceiptError: If stage, key, version or training evidence conflicts.
        ValueError: If structured receipt or profile validation fails.
    """
    if not isinstance(data, dict):
        raise ReceiptError("Expected a job receipt object")
    stage = plan["stage"]
    if "receipt_version" not in plan and not {
        "version",
        "stage",
        "effective",
    }.intersection(data):
        effective = _legacy_profile(plan)
        data = {**data, "version": 1, "stage": stage}
        if effective:
            data["effective"] = effective.model_dump()
    else:
        for version in (plan.get("receipt_version"), data.get("version")):
            if type(version) is not int or version != 1:
                raise ReceiptError(
                    "Unsupported receipt version; inspect the original job"
                )
        effective = (
            EffectiveProfile.model_validate(plan["effective"])
            if stage == "training"
            else None
        )
    if data.get("stage") != stage or data.get("key") != plan["key"]:
        raise ReceiptError("Receipt does not match the approved job")
    if stage == "training":
        trained = TrainingReceipt.model_validate(data)
        if (
            trained.effective != effective
            or trained.effective.profile != plan["profile"]
        ):
            raise ReceiptError("Worker profile differs from approval")
        if trained.effective.profile == "smoke":
            raise ReceiptError("Synthetic profiles cannot produce remote receipts")
        selection = plan.get("recipe", {}).get("training", {}).get("selection", {})
        if selection.get("strategy") == "saved":
            evidence = trained.metadata.get("training/parameters.json", {})
            if (
                evidence.get("selection_id") != selection["id"]
                or evidence.get("trainable_count") != selection["trainable"]
                or sorted(evidence.get("trainable", [])) != sorted(selection["names"])
            ):
                raise ReceiptError("Worker selection differs from approval")
        trained.check_metrics()
        selection = plan.get("recipe", {}).get("training", {}).get("selection", {})
        if selection.get("strategy") == "saved":
            receipt = trained.metadata.get("training/parameters.json", {})
            if (
                receipt.get("selection_id") != selection["id"]
                or sorted(receipt.get("trainable", [])) != sorted(selection["names"])
                or receipt.get("trainable_count") != selection["trainable"]
                or not receipt.get("changed_samples")
                or not receipt.get("frozen_checked")
            ):
                raise ReceiptError("Missing or inconsistent selection evidence")
    elif stage == "probe":
        ProbeReceipt.model_validate(data)
    elif stage == "evaluation":
        if EvaluationReceipt.model_validate(data).events:
            raise ReceiptError("Unexpected evaluation events")
    else:
        raise ReceiptError("Unknown job stage")
