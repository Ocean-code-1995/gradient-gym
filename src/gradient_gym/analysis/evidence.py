"""Normalize sealed task comparisons and audited Fundamentals summaries."""

import re
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from gradient_gym.artifacts.serialization import Row
from gradient_gym.execution.launch import COURSE_COMMAND_V1


class Task(BaseModel):
    """Keep both model scores together for all draws."""

    model_config = ConfigDict(strict=True, allow_inf_nan=False)
    task_id: int
    base: float = Field(ge=0, le=1)
    sft: float = Field(ge=0, le=1)
    gain: float = Field(ge=-1, le=1)


class Evidence(BaseModel):
    """Represent available evidence without fabricating missing task rows."""

    model_config = ConfigDict(strict=True, allow_inf_nan=False)
    source: Literal["aggregate", "task-level"]
    profile: str
    base: float = Field(ge=0, le=1)
    sft: float = Field(ge=0, le=1)
    gain_pp: float = Field(ge=-100, le=100)
    interval_pp: list[float] | None = Field(default=None, min_length=2, max_length=2)
    better: int = Field(ge=0)
    worse: int = Field(ge=0)
    tied: int = Field(ge=0)
    attempts: int = Field(gt=0)
    tasks: list[Task] = Field(default_factory=list)
    behavior: dict[str, dict[str, float]] = Field(default_factory=dict)

    @model_validator(mode="after")
    def consistent(self) -> Self:
        """Reject conflicting rounded scores, invalid intervals and unpaired inputs."""
        n = self.better + self.worse + self.tied
        if not n or abs(self.gain_pp - 100 * (self.sft - self.base)) > 0.016:
            raise ValueError("Inconsistent comparison")
        if (
            self.interval_pp
            and not -100 <= self.interval_pp[0] <= self.interval_pp[1] <= 100
        ):
            raise ValueError("Invalid interval")
        if self.source == "task-level":
            if (
                len(self.tasks) != n
                or len({t.task_id for t in self.tasks}) != n
                or any(abs(t.sft - t.base - t.gain) > 1e-12 for t in self.tasks)
            ):
                raise ValueError("Missing or inconsistent task pairs")
        elif self.tasks or n != 257:
            raise ValueError("Invalid course evidence")
        return self


def _behavior(logs: list[str], arm: str) -> dict[str, float]:
    values: dict[str, float] = {}
    prefix = f"[eval] /models/{arm}: "
    for line in logs:
        if not line.startswith(prefix):
            continue
        text = line[len(prefix) :]
        if m := re.fullmatch(r"evaluated in ([0-9]+(?:\.[0-9]+)?) min", text):
            values["minutes"] = float(m[1])
        if m := re.fullmatch(
            r"(\d{1,9}) model turns, (\d{1,9}) tokens per turn on average, (\d{1,9}) cut at --max-tokens",
            text,
        ):
            turns, tokens, cuts = map(int, m.groups())
            values.update(
                turns=turns,
                turns_per_generation=turns / 771,
                tokens_per_turn=tokens,
                truncations=cuts,
            )
    errors = [
        line[len(prefix) :]
        for line in logs
        if line.startswith(prefix) and "runs hit a tool error" in line
    ]
    if len(errors) == 1 and (
        match := re.fullmatch(
            r"(\d{1,3})/771 runs hit a tool error, (\d{1,3}) of them still passed every test(?: \([\d.]+%\))?",
            errors[0],
        )
    ):
        count, recovered = map(int, match.groups())
        if recovered <= count <= 771:
            values.update(
                tool_errors=count,
                tool_error_pct=100 * count / 771,
                generations=771,
                recovered=recovered,
            )
            if count:
                values["recovery_pct"] = 100 * recovered / count
    return values


def course_evidence(logs: list[str], protocol: Row) -> Evidence:
    """Read only recognized aggregate fields from the verified course transcript."""
    if (
        protocol.get("tasks") != 257
        or protocol.get("attempts") != 3
        or protocol.get("command") != COURSE_COMMAND_V1
        or protocol.get("scoring_policy") != "mbpp-all-tests-including-example-v1"
    ):
        raise ValueError("Unsupported course protocol; use the original report")
    scores = {}
    comparison = None
    for line in logs:
        if result := re.fullmatch(
            r"\[eval\] RESULT /models/(base|sft): mean fraction of hidden tests passed = (\d+(?:\.\d+)?)",
            line,
        ):
            if result[1] in scores:
                raise ValueError("Duplicate arm")
            scores[result[1]] = float(result[2])
        if line.startswith("[compare] /models/sft - /models/base:"):
            if comparison:
                raise ValueError("Ambiguous comparison")
            comparison = re.fullmatch(
                r"\[compare\] /models/sft - /models/base: ([+-]?\d+(?:\.\d+)?)(?: \[([+-]?\d+\.\d+), ([+-]?\d+\.\d+)\], share of draws above 0 \d+\.\d+,)? problems better/worse/tied (\d+)/(\d+)/(\d+)",
                line,
            )
    if not comparison or len(scores) != 2:
        raise ValueError("Incomplete course comparison")
    gain, lo, hi, wins, losses, ties = comparison.groups()
    return Evidence(
        source="aggregate",
        profile="Fundamentals",
        base=scores["base"],
        sft=scores["sft"],
        gain_pp=100 * float(gain),
        interval_pp=[100 * float(lo), 100 * float(hi)] if lo else None,
        better=int(wins),
        worse=int(losses),
        tied=int(ties),
        attempts=3,
        behavior={arm: _behavior(logs, arm) for arm in scores},
    )
