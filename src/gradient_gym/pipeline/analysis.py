"""Recompute paired summaries without running a model."""

import uuid
from datetime import UTC, datetime
from pathlib import Path

from gradient_gym.artifacts.analytics import parquet
from gradient_gym.artifacts.layout import component, locate, reserve
from gradient_gym.artifacts.manifest import (
    Manifest,
    fingerprint,
    inventory,
    load_manifest,
)
from gradient_gym.artifacts.reader import verify
from gradient_gym.artifacts.storage import Row, atomic_text, digest, save
from gradient_gym.evaluation.comparison.paired import DEFAULT_DRAWS, replay

from .history import evaluation_path


def analyze(root: Path, keys: list[str], draws: int = DEFAULT_DRAWS) -> Row:
    """Publish a fresh analysis for one or more matched evaluation jobs."""
    if not 1 <= len(keys) <= 32:
        raise ValueError("Choose 1–32 completed evaluations")
    results: list[Row] = []
    parents = set()
    group = None
    for key in keys:
        job = locate(key, root)
        record = load_manifest(job)
        if record.status != "succeeded" or not (job / "evaluation.json").exists():
            raise ValueError("Choose completed paired evaluations")
        folder = evaluation_path(job)
        child = load_manifest(folder)
        parent = (
            record.parent_run
            if record.metadata.get("action") in {"evaluate", "fresh"}
            else record.run_id
        )
        if parent in parents:
            raise ValueError("Choose one evaluation per trained run")
        parents.add(parent)
        if (
            child.evaluation_id != record.run_id
            or child.run_id != parent
            or child.experiment_id != record.experiment_id
            or verify(folder)
        ):
            raise ValueError("Damaged evaluation or invalid lineage")
        result = replay(folder, draws)
        signature = (record.experiment_id, digest(result["protocol"]))
        if group and group != signature:
            raise ValueError("Different experiment or evaluation protocol")
        group = signature
        results.append(
            {
                "run_id": parent,
                "evaluation_id": record.run_id,
                "name": record.run_name,
                "attempts_sha256": fingerprint(folder / "attempts.parquet"),
                **{
                    k: result[k]
                    for k in ("sft", "base", "gain_pp", "interval_pp", "verdict")
                },
            }
        )
    now = datetime.now(UTC)
    key = uuid.uuid4().hex
    dest = reserve(component(job.parents[2], "comparisons"), now, "paired", key)
    profile = result["protocol"]["profile"]
    seed = result["bootstrap_seed"]
    lines = [
        f"# {profile} · paired comparisons",
        "",
        f"{draws:,} bootstrap draws · seed {seed} · task uncertainty conditional on each checkpoint pair. Not a test between runs.",
        "",
        "Evaluation | Base | SFT | Gain (pp) | 95% CI (pp) | Verdict",
        "---|---:|---:|---:|---|---",
    ]
    for row in results:
        lo, hi = row["interval_pp"]
        lines.append(
            f"{row['evaluation_id']} | {row['base']:.2%} | {row['sft']:.2%} | {row['gain_pp']:+.2f} | [{lo:.2f}, {hi:.2f}] | {row['verdict']}"
        )
    report = "\n".join(lines) + "\n"
    metadata = {
        "draws": draws,
        "seed": seed,
        "origin": "replay",
        "protocol": signature[1],
        "profile": profile,
        "analysis_sha256": fingerprint(
            Path(__file__).parents[1] / "evaluation/comparison/paired.py"
        ),
    }
    save(dest / "comparison.json", {"id": key, **metadata, "results": results})
    parquet(dest / "results.parquet", results)
    atomic_text(dest / "report.md", report)
    manifest = Manifest(
        run_id=results[0]["run_id"],
        experiment=record.experiment,
        experiment_id=record.experiment_id,
        run_name="paired",
        comparison_id=key,
        created_at=now,
        completed_at=datetime.now(UTC),
        status="succeeded",
        artifacts=inventory(dest),
        metadata={**metadata, "evaluations": keys},
    )
    save(dest / "manifest.json", manifest.model_dump(mode="json"))
    return {
        "id": key,
        "results": results,
        "report": report,
        "path": str(dest.relative_to(root)),
    }
