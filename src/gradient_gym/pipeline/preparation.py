"""Prepare and inspect immutable, grouped task data."""

from collections import Counter
from pathlib import Path
from random import Random

from pydantic import ValidationError

from gradient_gym.artifacts.layout import (
    file,
)
from gradient_gym.artifacts.storage import Row, digest, read, save
from gradient_gym.config.models.recipe import Recipe
from gradient_gym.config.profiles import EffectiveProfile
from gradient_gym.data.loaders.mbpp import (
    COURSE,
    course_release_changed,
    questions,
    source,
)
from gradient_gym.data.splitting.grouped import partition
from gradient_gym.data.tokenization import encode
from gradient_gym.schemas.traces import Trace


def validate(rows: list[Row], recipe: Recipe, profile: EffectiveProfile) -> Row:
    """Report every malformed row without silently dropping data."""
    errors = []
    fingerprints = []
    for i, row in enumerate(rows):
        try:
            Trace.model_validate(row)
        except ValidationError as exc:
            errors.append(
                {"row": i, "reason": str(exc.errors(include_input=False)[0]["msg"])}
            )
            continue
        fingerprints.append(digest(row["messages"]))
    if errors:
        return {"rejected": errors, "rows": len(rows)}
    ids = {r["task_id"] for r in rows}
    groups = partition(ids, recipe.data.split, profile)
    assignment = {k: name for name, keys in groups.items() for k in keys}
    seen: dict[str, str] = {}
    counts: Counter[str] = Counter()
    for row, key in zip(rows, fingerprints, strict=True):
        group = assignment.get(row["task_id"])
        if group:
            if seen.setdefault(key, group) != group:
                raise ValueError("Duplicate trace crosses split boundary")
            counts[group] += 1
    return {
        "rows": len(rows),
        "unique_tasks": len(ids),
        "duplicates": len(rows) - len(set(fingerprints)),
        "source_hash": digest(rows),
        "assignments": groups,
        "counts": counts,
        "rejected": [],
        "release_changed": recipe.data.dataset == COURSE
        and course_release_changed(len(rows), len(ids)),
    }


def prepare(
    path: Path,
    recipe: Recipe,
    profile: EffectiveProfile,
    validate_only: bool = False,
    *,
    reviewed_groups: int | None = None,
) -> Row:
    """Persist source identity, splits, tokenized examples and inspection summary."""
    revision = recipe.data.revision
    rows = source(recipe)
    report = validate(rows, recipe, profile)
    save(file(path, "resolved.json"), recipe.model_dump())
    save(file(path, "split-manifest.json"), report)
    if report["rejected"]:
        raise ValueError(
            f"{len(report['rejected'])} invalid rows: {report['rejected'][:3]}"
        )
    if reviewed_groups is not None and (
        recipe.data.revision != revision or report["unique_tasks"] != reviewed_groups
    ):
        raise ValueError(
            "Training revision or task count differs from the reviewed split"
        )
    if validate_only:
        return report
    from transformers import AutoTokenizer
    from trl.chat_template_utils import get_training_chat_template

    tok = AutoTokenizer.from_pretrained(
        recipe.model.name, revision=recipe.model.revision
    )
    template = get_training_chat_template(tok, require_prefix_preservation=False)
    if not template:
        raise ValueError("Unsupported training template")
    groups = report["assignments"]
    partitions = {}
    for name in ("train", "validation"):
        partitions[name] = [
            encode(row, tok, template, recipe.training.max_length)
            for row in rows
            if row["task_id"] in groups[name]
        ]
    data = [*partitions["train"], *partitions["validation"]]
    tasks = questions(groups["validation"], recipe.data.benchmark_revision)
    payload = {
        "raw": {
            name: [
                {
                    "messages": r["messages"],
                    "tools": r["tools"],
                    "chat_template_kwargs": {"enable_thinking": False},
                }
                for r in rows
                if r["task_id"] in groups[name]
            ]
            for name in partitions
        },
        "partitions": partitions,
        "tasks": tasks,
        "tools": rows[0]["tools"],
    }
    report.update(
        template=digest(template),
        prepared_hash=digest(payload),
        examples=len(data),
        lengths=[len(r["labels"]) for r in data],
        supervised=[sum(t != -100 for t in r["labels"]) for r in data],
        truncation_rate=sum(r["truncated"] for r in data) / len(data),
    )
    save(file(path, "prepared.json"), payload)
    save(file(path, "dataset-report.json"), report)
    save(
        path / "data/fingerprints.json",
        {k: report[k] for k in ("source_hash", "template", "prepared_hash")},
    )
    save(path / "data/dataset.json", recipe.data.model_dump())
    return report


def verified(path: Path) -> Row:
    """Reject stale or modified prepared inputs."""
    payload = read(file(path, "prepared.json"))
    if digest(payload) != read(file(path, "dataset-report.json"))["prepared_hash"]:
        raise ValueError("Prepared data changed; prepare again")
    return payload


def inspect(path: Path, sample: int) -> list[Row]:
    """Sample only the display, never validation coverage."""
    from transformers import AutoTokenizer

    config = Recipe.model_validate(read(file(path, "resolved.json")))
    tok = AutoTokenizer.from_pretrained(
        config.model.name, revision=config.model.revision, local_files_only=True
    )
    data = [
        dict(partition=k, **r)
        for k, rows in verified(path)["partitions"].items()
        for r in rows
    ]
    result = Random(config.experiment.seed).sample(data, min(sample, len(data)))
    for row in result:
        row["tokens"] = tok.convert_ids_to_tokens(row["input_ids"])
        row["fraction"] = sum(t != -100 for t in row["labels"]) / len(row["labels"])
    return result
