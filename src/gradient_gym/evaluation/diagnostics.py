"""Summarize sandbox outcomes without exporting model code or exceptions."""

from dataclasses import dataclass
from typing import Literal

Outcome = Literal[
    "passed",
    "format",
    "syntax",
    "runtime",
    "memory_limit",
    "timeout",
    "incorrect",
    "unknown",
]
Phase = Literal["answer", "tests", "complete"]


@dataclass(frozen=True)
class Result:
    """Keep test credits independent from the first observed failure."""

    passed: int
    outcome: Outcome
    phase: Phase


def reason(error: str | None, phase: Phase) -> Outcome:
    """Map only the bounded code returned by the interpreter."""
    if error == "assertion":
        return "incorrect" if phase == "tests" else "runtime"
    if error == "syntax":
        return "syntax"
    return "runtime" if error == "runtime" else "unknown"
