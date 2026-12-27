"""Pin public revisions and join original tasks without teacher answers."""

from typing import Any

from gradient_gym.artifacts.storage import Row, digest
from gradient_gym.config.models.recipe import Recipe
from gradient_gym.data.contracts import ResolvedSource

from .jsonl import load_jsonl

COURSE = "training-agents-course/mbpp-teacher-traces"
MBPP = "google-research-datasets/mbpp"


def pinned(sha: str | None) -> str:
    """Do not fall back to a moving ref."""
    if not sha:
        raise ValueError("Cannot pin revision")
    return sha


def load_course_train(revision: str) -> Any:
    """Read the same public, revision-pinned training split on both machines."""
    try:
        from datasets import load_dataset
    except ImportError as exc:
        raise ValueError(
            "Install the training extra to verify course task IDs (make install)."
        ) from exc
    return load_dataset(COURSE, revision=revision, split="train", token=False)


def course_group_count(revision: str) -> int:
    """Count distinct pinned training IDs; the dataset cache may hold full rows."""
    try:
        ids = list(load_course_train(revision)["task_id"])
    except Exception as exc:
        raise ValueError(
            "Cannot verify course training task IDs. Check dependencies (make install), "
            "dataset revision and Hub access, then review again."
        ) from exc
    if not ids or any(type(task) is not int for task in ids):
        raise ValueError("Invalid course training task IDs; check the pinned release")
    count = len(set(ids))
    if course_release_changed(len(ids), count):
        raise ValueError("Course dataset changed; review the pinned release")
    return count


def course_release_changed(rows: int, tasks: int) -> bool:
    """Match the worker release guard; never use these counts as evidence."""
    return (rows, tasks) != (1380, 385)


def source(recipe: Recipe) -> ResolvedSource:
    """Pin model and benchmark revisions on a private copy of the recipe.

    Returns:
        Course rows with the resolved Hub revision, or local JSONL rows with
        a content digest as their revision. Local traces still use the Hub
        model and original MBPP benchmark.
    """
    from huggingface_hub import HfApi

    api = HfApi(token=False)
    recipe = recipe.model_copy(deep=True)
    m, d = recipe.model, recipe.data
    m.revision = pinned(api.model_info(m.name, revision=m.revision).sha)
    d.benchmark_revision = pinned(
        api.dataset_info(MBPP, revision=d.benchmark_revision).sha
    )
    if d.dataset == COURSE:
        d.revision = pinned(api.dataset_info(COURSE, revision=d.revision).sha)
        rows = list(load_course_train(d.revision))
    else:
        rows = load_jsonl(d.dataset)
        d.revision = digest(rows)
    return ResolvedSource(recipe, rows)


def questions(ids: list[int], revision: str) -> list[Row]:
    """Join validation IDs to original MBPP questions, never teacher answers.

    Args:
        ids: Distinct validation task IDs. An empty list skips the lookup.
        revision: Pinned revision of the original benchmark, not the traces.

    Returns:
        Prompts, setup and tests ordered by task ID for local evaluation.

    Raises:
        ValueError: If a requested task is missing, repeated or has no tests.
    """
    from datasets import load_dataset

    tasks = {}
    if not ids:
        return []
    for p in load_dataset(MBPP, "full", revision=revision, split="train+validation"):
        if p["task_id"] in ids:
            if not p["test_list"] or p["task_id"] in tasks:
                raise ValueError("Ambiguous or empty MBPP problem")
            tasks[p["task_id"]] = {
                k: p[k] for k in ("task_id", "text", "test_list", "test_setup_code")
            }
    if set(tasks) != set(ids):
        raise ValueError("Unmatched validation task IDs; use original MBPP IDs")
    return [tasks[i] for i in sorted(ids)]
