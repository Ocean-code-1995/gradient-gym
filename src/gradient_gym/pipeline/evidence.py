"""Resolve the immutable evaluation linked to one successful job."""

from pathlib import Path

from gradient_gym.analysis.evidence import Evidence, course_evidence
from gradient_gym.artifacts.layout import component
from gradient_gym.artifacts.manifest import load_manifest
from gradient_gym.artifacts.reader import verify
from gradient_gym.artifacts.storage import digest, read
from gradient_gym.evaluation.comparison.paired import replay

from .history import evaluation_path


def verified_source(path: Path) -> tuple[Path, dict[str, object], bool]:
    """Check only the relevant inventories, avoiding large checkpoint reads."""
    job = load_manifest(path)
    if job.status != "succeeded" or "evaluation.json" not in {
        a.path for a in job.artifacts
    }:
        raise ValueError("Select a completed evaluation")
    from gradient_gym.artifacts.manifest import fingerprint

    link = component(path, "evaluation.json")
    if fingerprint(link) != next(
        a.sha256 for a in job.artifacts if a.path == "evaluation.json"
    ):
        raise ValueError("Damaged evaluation link")
    if read(link).get("evaluation", job.run_id) != job.run_id:
        raise ValueError("Mismatched evaluation identity")
    folder = evaluation_path(path)
    child = load_manifest(folder)
    if (
        child.status != "succeeded"
        or child.run_id not in {job.run_id, job.parent_run}
        or child.evaluation_id != job.run_id
        or child.experiment_id != job.experiment_id
        or verify(folder)
    ):
        raise ValueError("Damaged evaluation or invalid lineage")
    course = child.metadata.get("origin") == "course"
    files = {a.path for a in child.artifacts}
    if not {"protocol.json", "course.json" if course else "attempts.parquet"} <= files:
        raise ValueError("Missing sealed analysis inputs")
    protocol = read(component(folder, "protocol.json"))
    if digest(protocol) != child.metadata.get("protocol"):
        raise ValueError("Protocol mismatch")
    if course and "attempts.parquet" in files:
        raise ValueError("Unsupported course attempt artifact")
    return folder, protocol, course


def resolve_evidence(path: Path) -> tuple[Evidence, Path]:
    """Replay complete pairs or preserve the original aggregate course evidence."""
    folder, protocol, course = verified_source(path)
    if course:
        return course_evidence(read(component(folder, "course.json")), protocol), folder
    return Evidence.model_validate(
        {
            **replay(folder),
            "source": "task-level",
            "profile": protocol["profile"],
            "attempts": protocol["attempts"],
        }
    ), folder
