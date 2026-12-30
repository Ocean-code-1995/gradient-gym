"""Coordinate verified retrospective analysis without model or provider access."""

from pathlib import Path

from gradient_gym.analysis.engine import calculate
from gradient_gym.analysis.settings import Statistics
from gradient_gym.artifacts.layout import identity
from gradient_gym.artifacts.manifest import fingerprint, load_manifest
from gradient_gym.artifacts.serialization import Row, read
from gradient_gym.artifacts.statistics import publish_statistics
from gradient_gym.reporting.statistics import markdown

from .evidence import resolve_evidence


def statistics_report(
    path: Path, options: Statistics | None = None, *, persist: bool = False
) -> Row:
    """Preview a sealed result or explicitly save a separate dated analysis."""
    data, folder = resolve_evidence(path)
    meta = load_manifest(folder).metadata
    cfg = options or Statistics()
    result = calculate(data, cfg)
    source = "Course report" if not data.tasks else "Resampled tasks"
    draws = meta.get("bootstrap_draws") if not data.tasks else cfg.bootstrap.n_resamples
    seed = meta.get("bootstrap_seed") if not data.tasks else cfg.seed
    if draws is not None and seed is not None:
        source += f" · {draws} draws · seed {seed}"
    result.update(
        version=1,
        evaluation_id=identity(path),
        source_sha256=fingerprint(folder / "manifest.json"),
        protocol_sha256=meta["protocol"],
        interval_source=source,
        settings=cfg.model_dump(),
    )
    if any(a.path == "models.json" for a in load_manifest(folder).artifacts):
        design = read(folder / "models.json")
        result["models"] = {
            role: design[role]["label"] + " @ " + design[role]["revision"]
            for role in ["reference", "candidate"]
        }
    result["markdown"] = markdown(result)
    if persist:
        result["path"] = publish_statistics(path, result)
    return result
