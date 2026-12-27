"""Validate MBPP rows before any tokenizer or model is loaded."""

from pydantic import ValidationError

from gradient_gym.artifacts.storage import Row, digest
from gradient_gym.config.models.recipe import Recipe
from gradient_gym.config.profiles import EffectiveProfile
from gradient_gym.data.loaders.mbpp import COURSE, course_release_changed
from gradient_gym.data.splitting.grouped import partition
from gradient_gym.schemas.traces import Trace

from .integrity import count_isolated_rows


def validate(rows: list[Row], recipe: Recipe, profile: EffectiveProfile) -> Row:
    """Validate the full trace pool before applying profile limits.

    Returns:
        Row count and indexed rejection reasons on schema failure. Otherwise,
        return task assignments, selected row counts, a source fingerprint
        and release diagnostics. The course release flag is not a pin.

    Raises:
        ValueError: If groups cannot be allocated or a conversation crosses
            a split boundary.
    """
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
    counts = count_isolated_rows(rows, fingerprints, groups)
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
