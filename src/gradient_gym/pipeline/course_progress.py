"""Translate only audited course milestones into provisional journal observations."""

import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from gradient_gym.artifacts.storage import Row, emit, events
from gradient_gym.execution.deployment import COURSE_REV, COURSE_SHA

_SCORE = r"(0(?:\.[0-9]{1,10})?|1(?:\.0{1,10})?)"
_PREFIX = r"\[eval\] /models/(base|sft): "
_START = re.compile(_PREFIX + r"server up, evaluating 771 problems")
_POINT = re.compile(_PREFIX + r"([1-9][0-9]{0,2})/771, running mean " + _SCORE)
_RESULT = re.compile(
    r"\[eval\] RESULT /models/(base|sft): mean fraction of hidden tests passed = "
    + _SCORE
)


class Progress(BaseModel):
    """Track an arm independently; only a validated receipt supplies final scores."""

    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False)
    arm: Literal["base", "sft"]
    kind: Literal["server_ready", "sampling", "arm_result"]
    done: int = Field(ge=0, le=771)
    total: Literal[771] = 771
    running_mean: float | None = Field(default=None, ge=0, le=1)


def parse_progress(line: str) -> Progress | None:
    """Ignore unsupported lines without exposing untrusted provider output."""
    line = line.strip()
    if m := _START.fullmatch(line):
        return Progress(
            arm="base" if m[1] == "base" else "sft", kind="server_ready", done=0
        )
    if m := _POINT.fullmatch(line):
        count = int(m[2])
        if count <= 771:
            return Progress(
                arm="base" if m[1] == "base" else "sft",
                kind="sampling",
                done=count,
                running_mean=float(m[3]),
            )
    if m := _RESULT.fullmatch(line):
        return Progress(
            arm="base" if m[1] == "base" else "sft",
            kind="arm_result",
            done=771,
            running_mean=float(m[2]),
        )
    return None


def record_progress(path: Path, plan: Row, points: list[Progress]) -> None:
    """Replay monotonically under the existing monitor lock, outside worker IDs."""
    if (
        not points
        or plan["stage"] != "evaluation"
        or plan.get("course_revision") != COURSE_REV
        or plan.get("course_sha") != COURSE_SHA
        or (plan["recipe"].get("evaluation") or {}).get("protocol")
        != "hf_training_agents_fundamentals"
    ):
        return
    latest = {
        e["arm"]: (e["done"], e["kind"] == "arm_result")
        for e in events(path)
        if e["stage"] == "course_progress"
    }
    for point in points:
        position = (point.done, point.kind == "arm_result")
        if position <= latest.get(point.arm, (-1, False)):
            continue
        if point.arm == "base" and "sft" in latest:
            continue
        emit(
            path,
            "course_progress",
            attempt=plan["key"],
            category="evaluation",
            **point.model_dump(exclude_none=True),
        )
        latest[point.arm] = position
