"""Pin public revisions and join original tasks without teacher answers."""

import json
from pathlib import Path

from gradient_gym.artifacts.storage import Row, digest
from gradient_gym.config.models.recipe import Recipe

COURSE = "training-agents-course/mbpp-teacher-traces"
MBPP = "google-research-datasets/mbpp"


def pinned(sha: str | None) -> str:
    """Do not fall back to a moving ref."""
    if not sha:
        raise ValueError("Cannot pin revision")
    return sha


def source(recipe: Recipe) -> list[Row]:
    """Resolve Hub references and register an optional local JSONL fingerprint."""
    from datasets import load_dataset
    from huggingface_hub import HfApi

    api = HfApi(token=False)
    m, d = recipe.model, recipe.data
    m.revision = pinned(api.model_info(m.name, revision=m.revision).sha)
    d.benchmark_revision = pinned(
        api.dataset_info(MBPP, revision=d.benchmark_revision).sha
    )
    if d.dataset == COURSE:
        d.revision = pinned(api.dataset_info(COURSE, revision=d.revision).sha)
        return list(load_dataset(COURSE, revision=d.revision, split="train"))
    root = Path("data").resolve()
    path = (root / d.dataset).resolve()
    if not path.is_relative_to(root) or path.suffix != ".jsonl":
        raise ValueError("Use the course dataset or a JSONL file under data/")
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    d.revision = digest(rows)
    return rows


def questions(ids: list[int], revision: str) -> list[Row]:
    """Return only validated development prompts, setup and tests."""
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
