"""Validate paired answers before isolated execution and publish counts only."""

import re
from pathlib import Path

from gradient_gym.artifacts.analytics import seal_evaluation
from gradient_gym.artifacts.layout import evaluation_dir, identity
from gradient_gym.artifacts.scoring_progress import checkpoint, restore
from gradient_gym.artifacts.serialization import atomic_text
from gradient_gym.artifacts.storage import Row, digest, emit, save
from gradient_gym.evaluation.comparison.paired import persist
from gradient_gym.evaluation.diagnostics import Outcome, Phase, Result, reason
from gradient_gym.evaluation.sandbox import SandboxMemoryLimit, isolated
from gradient_gym.evaluation.sandbox import ready_image as image_id
from gradient_gym.evaluation.scoring import select_tests
from gradient_gym.evaluation.seeds import attempt_seed
from gradient_gym.execution.benchmark import schedule, tasks
from gradient_gym.execution.cancellation import check_cancel

from .benchmark_design import reference_rows, scorer_versions, scoring_design


def score(image: str, task: Row, answer: str) -> Result:
    """Score one completion inside its own networkless container."""
    match = re.fullmatch(r"\s*```(?:python|py)?\s*\n(.*?)\n```\s*", answer, re.S)
    code = match[1] if match else answer
    with isolated(image) as session:
        if task["test_setup_code"] and not session.execute(task["test_setup_code"])[0]:
            raise ValueError("Invalid MBPP setup")
        phase: Phase = "answer"
        malformed = not code.strip() or (
            not match and answer.lstrip().startswith("```")
        )
        try:
            if not session.execute(code)[0]:
                return Result(
                    0,
                    "format" if malformed else reason(session.last_error, phase),
                    phase,
                )
            phase = "tests"
            first: Outcome | None = None
            passed = 0
            for test in select_tests(task).scored:
                if session.execute(test)[0]:
                    passed += 1
                elif first is None:
                    first = reason(session.last_error, phase)
            if first is None:
                return Result(passed, "passed", "complete")
            return Result(passed, "format" if malformed else first, phase)
        except SandboxMemoryLimit:
            return Result(0, "memory_limit", phase)
        except TimeoutError:
            return Result(0, "timeout", phase)


def validate(plan: Row, data: Row) -> None:
    """Reject stale, truncated or oversized results before any sandbox starts."""
    d = plan["design"]
    items = data["answers"]
    if (
        data["version"] != 1
        or data["key"] != plan["key"]
        or data["design"] != digest(d)
        or data["device"] != d["device"]
        or not isinstance(items, list)
        or len(items) != len(schedule(d["protocol"], bool(d["reuse"])))
        or any(not isinstance(s, str) or len(s) > 131072 for s in items)
    ):
        raise ValueError("Invalid generation receipt")


def finalize(path: Path, plan: Row, data: Row, scratch: Path) -> None:
    """Recheck provenance, score in schedule order and seal replayable evidence."""
    validate(plan, data)
    d = scoring_design(plan["design"]) if plan.get("replay_of") else plan["design"]
    p = d["protocol"]
    questions = tasks(len(p["ids"]))
    if (
        p["software"] != scorer_versions()
        or digest(questions) != p["tasks"]
        or image_id() != p["image"]
    ):
        raise ValueError("Scoring inputs changed")
    lookup = {q["task_id"]: q for q in questions}
    rows: list[Row] = []
    if d["reuse"]:
        rows = reference_rows(path.parents[3], d["previous"], p)
        if digest(rows) != d["reuse"]:
            raise ValueError("Reference scores changed")
    details: list[Row] = []
    work = schedule(p, bool(rows))
    binding = digest([plan["receipt_digest"], d])
    prefix = restore(scratch, binding)["results"]
    if len(prefix) > len(work):
        raise ValueError("Invalid scoring progress")
    emit(path, "scoring", step=len(prefix), total=len(work))
    for i, ((role, key, a), answer) in enumerate(
        zip(work, data["answers"], strict=True), 1
    ):
        check_cancel(path)
        task = lookup[key]
        if i <= len(prefix):
            previous = prefix[i - 1]
            if (previous["role"], previous["task_id"], previous["attempt"]) != (
                role,
                key,
                a,
            ):
                raise ValueError("Unexpected scoring progress order")
            result = Result(previous["passed"], previous["outcome"], previous["phase"])
        else:
            try:
                result = score(p["image"], task, answer)
            except Exception as error:
                failure = {
                    "role": role,
                    "task": key,
                    "attempt": a + 1,
                    "reason": "Sandbox stopped or exceeded output limit"
                    if str(error) == "Worker stopped or exceeded output limit"
                    else "Isolated scorer unavailable",
                }
                checkpoint(scratch, binding, details, failure)
                raise
        rows.append(
            {
                "role": role,
                "task_id": key,
                "attempt": a,
                "protocol": digest(p),
                "seed": attempt_seed(p["seed"], key, a),
                "passed": result.passed,
                "total": len(select_tests(task).scored),
            }
        )
        details.append({**rows[-1], "outcome": result.outcome, "phase": result.phase})
        if i <= len(prefix):
            if previous != details[-1]:
                raise ValueError("Scoring progress does not match attempt")
            continue
        if i % 10 == 0 or i == len(work):
            checkpoint(scratch, binding, details)
        if i % 5 == 0 or i == len(work):
            emit(path, "scoring", step=i, total=len(work))
    check_cancel(path)
    emit(path, "analysis")
    folder = evaluation_dir(path, identity(path), True)
    persist(folder, rows, p)
    report = folder / "report.md"
    atomic_text(
        report,
        f"Reference: {d['reference']['label']} → Candidate: {d['candidate']['label']}\n\n"
        + report.read_text()
        .replace("Base ", "Reference ")
        .replace("→ SFT ", "→ Candidate "),
    )
    save(folder / "models.json", d)
    from .failure_analysis import publish

    publish(path, folder, d, details, data["answers"])
    seal_evaluation(path, folder)
    save(
        path / "evaluation.json", {"run": identity(path), "evaluation": identity(path)}
    )
