"""Coordinate preparation, baseline, training and paired evaluation."""

import shutil
from pathlib import Path

from gradient_gym.artifacts.layout import evaluation_dir, file, identity
from gradient_gym.artifacts.storage import (
    Row,
    candidate_digest,
    digest,
    emit,
    read,
    save,
)
from gradient_gym.config.models.recipe import Recipe
from gradient_gym.config.profiles import EffectiveProfile
from gradient_gym.data.prepared import verified
from gradient_gym.evaluation.baseline import reusable_baseline
from gradient_gym.evaluation.comparison.paired import persist
from gradient_gym.evaluation.protocol import protocol

from .eligibility import PREPARED_FILES, require_source
from .preparation import prepare
from .processes import stage


def _baseline(path: Path, source: Path, previous: Path, info: Row, fresh: bool) -> Path:
    """Bind the evaluation identity before reusing or computing the baseline."""
    folder = evaluation_dir(source, identity(path), True)
    save(folder / "protocol.json", info)
    save(
        path / "evaluation.json",
        {"run": identity(source), "evaluation": identity(path)},
    )
    rows = reusable_baseline(previous, info) if previous != path and not fresh else None
    if rows is not None:
        save(folder / "base.json", rows)
        emit(path, "base", reused=identity(previous), baseline_digest=digest(rows))
    else:
        stage(path, source, "base")
    return folder


def run_real(
    path: Path, request: Row, recipe: Recipe, effective: EffectiveProfile
) -> Row:
    """Coordinate a local action using the recorded schedule.

    Preparation and baseline actions can return early. A development run
    without validation trains only. Resume trains from prepared inputs;
    saved evaluation uses an existing candidate. Fresh bypasses baseline reuse.

    Args:
        path: Current request directory, also the source for a new run.
        request: Validated action, profile and optional source identity.
        recipe: Requested settings for eligibility and preparation.
        effective: Recorded limits shared by the isolated stages.

    Returns:
        Completion metadata for the writer. A saved evaluation belongs to
        the source run but is identified by the current request ID.
    """
    profile = request["profile"]
    source = (
        require_source(
            path.parents[3],
            request["source"],
            request["action"],
            recipe,
            profile,
            effective,
        )
        if request["source"]
        else path
    )
    if request["action"] in ("run", "resume"):
        from gradient_gym.models.loading import preflight

        preflight(recipe, path)
    previous = source
    if source != path:
        for f in PREPARED_FILES:
            file(path, f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(file(source, f), file(path, f))
        if request["action"] == "resume":
            source = path
    else:
        emit(path, "prepare", status="running")
        report = prepare(path, recipe, effective, request["action"] == "validate")
        if request["action"] in ("validate", "prepare"):
            return {"rows": report["rows"]}
    data = verified(source)
    if (
        not data["tasks"]
        and source == path
        and profile == "development"
        and request["action"] != "baseline"
    ):
        emit(
            path, "training", detail="No validation tasks; training only, no comparison"
        )
        del data
        stage(path, source, "training")
        return {"training_only": True}
    if not data["tasks"]:
        raise ValueError(
            "Development evaluation needs validation IDs; use a grouped split"
        )
    resolved = Recipe.model_validate(read(file(source, "resolved.json")))
    info = protocol(resolved, data, effective)
    del data  # Release tokenized traces before spawning model processes.
    folder = _baseline(path, source, previous, info, request["action"] == "fresh")
    if request["action"] == "baseline":
        return {"baseline": identity(path)}
    if source == path:
        stage(path, source, "training")
    if source != path:
        # Baseline inference can run for hours. Recheck the sealed parent before SFT inference.
        require_source(
            path.parents[3],
            request["source"],
            request["action"],
            recipe,
            profile,
            effective,
        )
    checkpoint_hash = read(file(source, "training.json"))["candidate_digest"]
    if (
        source == path
        and candidate_digest(file(source, "candidate")) != checkpoint_hash
    ):
        raise ValueError("Saved candidate changed; refusing comparison")
    save(
        folder / "candidate.json", {"run": identity(source), "digest": checkpoint_hash}
    )
    stage(path, source, "sft")
    emit(path, "comparison")
    persist(folder, read(folder / "base.json") + read(folder / "sft.json"), info)
    return {"evaluation": identity(path)}
