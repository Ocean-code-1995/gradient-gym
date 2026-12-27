"""Parse and publish official course scores independently of job control."""

import re
from pathlib import Path

from gradient_gym.artifacts.analytics import seal_evaluation
from gradient_gym.artifacts.layout import evaluation_dir, identity, locate
from gradient_gym.artifacts.storage import Row, atomic_text, save
from gradient_gym.execution.launch import COURSE_COMMAND_V1


def course_report(path: Path, plan: Row, data: Row) -> None:
    """Seal an aggregate course report without synthesizing local attempts.

    Only the audited script and command receive known sampling and bootstrap
    metadata. Aggregate logs cannot support local per-task bootstrap replay.

    Args:
        path: Evaluation job run that will reference the sealed child.
        plan: Source and revision metadata updated with scores and comparison.
        data: Official worker logs and command identity.

    Raises:
        ValueError: If either score is missing or invalid, or the comparison
            counts do not cover all 257 course tasks.
    """
    logs = data["logs"]
    compare = (
        next(
            line
            for line in reversed(logs)
            if line.startswith("[compare] /models/sft - /models/base:")
        )
        if any(
            line.startswith("[compare] /models/sft - /models/base:") for line in logs
        )
        else ""
    )
    scores = {
        name: float(score)
        for name, score in re.findall(
            r"\[eval\] RESULT /models/(base|sft): mean fraction of hidden tests passed = ([0-9.]+)",
            "\n".join(logs),
        )
    }
    if set(scores) != {"base", "sft"} or not all(0 <= v <= 1 for v in scores.values()):
        raise ValueError("Missing official scores")
    plan["scores"] = scores
    counts = re.search(r"better/worse/tied (\d+)/(\d+)/(\d+)", compare)
    if not counts or sum(map(int, counts.groups())) != 257:
        raise ValueError("Incomplete course result")
    # This digest, not the moving deployment default, identifies the audited script.
    known = (
        plan["course_sha"]
        == "f252460c40be0232f70cbb84737aa8d7066d2ccc63fbae640cf001beab63d403"
        and plan["course_revision"] == "65b2aa74e5b3e6bb1abaea2228ee7cdb3220a4c1"
        and data["command"] == COURSE_COMMAND_V1
    )
    owner = locate(plan["source"], path.parents[3])
    folder = evaluation_dir(owner, identity(path), True)
    save(
        folder / "protocol.json",
        {k: plan[k] for k in ("course_revision", "course_sha", "revision", "repo")}
        | {"command": data["command"], "tasks": 257}
        | (
            {"attempts": 3, "scoring_policy": "mbpp-all-tests-including-example-v1"}
            if known
            else {}
        ),
    )
    save(folder / "course.json", logs)
    atomic_text(
        folder / "report.md",
        "# Fundamentals · 257 tasks"
        + (
            " × 3 samples\n\nAll tests count, including the shown example."
            if known
            else ""
        )
        + "\n\n"
        + "\n".join("    " + line for line in logs)
        + "\n",
    )
    seal_evaluation(
        owner, folder, origin="course", bootstrap=(5000, 0) if known else None
    )
    save(
        path / "evaluation.json", {"run": identity(owner), "evaluation": identity(path)}
    )
    plan["comparison"] = compare
