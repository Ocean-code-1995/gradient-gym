"""Bind one isolated model worker to verified inputs and durable progress."""

from pathlib import Path
from typing import Literal

from gradient_gym.artifacts.layout import file
from gradient_gym.artifacts.storage import Row, digest, emit, read, save
from gradient_gym.config.models.recipe import Recipe
from gradient_gym.data.prepared import verified
from gradient_gym.evaluation.base import Evaluator
from gradient_gym.evaluation.contracts import (
    EvaluationContext,
    EvaluationSettings,
    EvaluationTask,
)
from gradient_gym.evaluation.evaluators.mbpp import MBPPEvaluator
from gradient_gym.evaluation.protocol import benchmark_identity
from gradient_gym.evaluation.scoring import select_tests
from gradient_gym.evaluation.seeds import attempt_seed
from gradient_gym.execution.cancellation import check_cancel
from gradient_gym.models.loading import load_model


def _record(
    evaluator: Evaluator, context: EvaluationContext, folder: Path, job: Path
) -> None:
    """Persist valid attempts immediately but publish only a complete arm."""
    settings = context.settings
    remaining = {
        (task.task_id, i): len(task.tests.scored)
        for task in context.tasks
        for i in range(settings.attempts)
    }
    total = len(remaining)
    rows: list[Row] = []
    for result in evaluator.evaluate(context):
        key = (result.task_id, result.attempt)
        if (
            result.role != context.role
            or result.protocol != settings.fingerprint
            or remaining.pop(key, None) != result.total
            or result.seed != attempt_seed(settings.seed, *key)
        ):
            raise ValueError(f"Duplicate or incompatible observation: {key}")
        rows.append(result.model_dump())
        save(folder / f"{context.role}.partial.json", rows)
        emit(
            job,
            context.role,
            done=len(rows),
            total=total,
            mean=sum(r["score"] for r in rows) / len(rows),
        )
    if remaining:
        raise ValueError("Incomplete evaluation; missing task attempts")
    check_cancel(job)
    save(folder / f"{context.role}.json", rows)


def run_evaluation(
    path: Path,
    folder: Path,
    role: Literal["base", "sft"],
    job: Path,
    *,
    evaluator: Evaluator | None = None,
) -> None:
    """Evaluate one role in a fresh worker using verified source inputs.

    Args:
        path: Source run with prepared data and any saved candidate.
        folder: Child evaluation directory holding the shared protocol.
        role: Original base or fine-tuned candidate.
        job: Current request directory for cancellation and progress.
        evaluator: Optional test implementation of the observation contract.

    Partial files retain completed attempts on interruption. Only a complete
    set of compatible observations is published for paired comparison.
    """
    info = read(folder / "protocol.json")
    recipe = Recipe.model_validate(read(file(path, "resolved.json")))
    data = verified(path)
    tasks = tuple(
        EvaluationTask(
            p["task_id"], p["text"], p["test_setup_code"] or "pass", select_tests(p)
        )
        for p in data["tasks"]
    )
    if (
        not tasks
        or len({t.task_id for t in tasks}) != len(tasks)
        or type(info["attempts"]) is not int
        or info["attempts"] < 1
    ):
        raise ValueError("Invalid evaluation design")
    expected = benchmark_identity(recipe, data)
    if any(info.get(k) != value for k, value in expected.items()):
        raise ValueError("Evaluation protocol changed; start a fresh evaluation")
    settings = EvaluationSettings(
        info["seed"], info["attempts"], info["image"], digest(info)
    )
    check_cancel(job)
    model, tokenizer = load_model(recipe, path, role, job)
    model.eval()
    context = EvaluationContext(
        model,
        tokenizer,
        tasks,
        data["tools"],
        role,
        settings,
        lambda: check_cancel(job),
    )
    _record(MBPPEvaluator() if evaluator is None else evaluator, context, folder, job)
