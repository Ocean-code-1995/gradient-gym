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
    path: Path,
    options: Statistics | None = None,
    *,
    persist: bool = False,
    reverse: bool = False,
    solvability: list[int] | None = None,
) -> Row:
    """Preview a sealed result or explicitly save a separate dated analysis."""
    data, folder = resolve_evidence(path)
    if reverse:
        if not data.tasks:
            raise ValueError("Aggregate reports require original orientation")
        data = data.model_copy(
            update={
                "base": data.sft,
                "sft": data.base,
                "gain_pp": -data.gain_pp,
                "better": data.worse,
                "worse": data.better,
                "tasks": [
                    t.model_copy(update={"base": t.sft, "sft": t.base, "gain": -t.gain})
                    for t in data.tasks
                ],
            }
        )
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
        if reverse:
            models = result["models"]
            result["models"] = {
                "reference": models["candidate"],
                "candidate": models["reference"],
            }
    result["reversed"] = reverse
    result["markdown"] = markdown(result)
    if solvability is not None:
        from gradient_gym.analysis.engine import sign_p

        _, left, right, _ = solvability
        p = sign_p(left, right)
        result["solvability"] = solvability
        result["mcnemar"] = p
        result["markdown"] += (
            f"\nSolved only by reference: {left}; only by candidate: {right}. Exact two-sided McNemar p = {p if p is not None else 'unavailable (no discordant tasks)'}.\n"
        )
    if persist:
        result["path"] = publish_statistics(path, result)
    return result
