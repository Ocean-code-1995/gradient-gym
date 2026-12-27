"""Write a previously calculated comparison and publish its manifest last."""

import uuid
from datetime import UTC, datetime
from pathlib import Path

from .analytics import parquet
from .layout import component, reserve
from .manifest import Manifest, inventory
from .serialization import Row, atomic_text, save


def publish_comparison(
    root: Path,
    experiment_dir: Path,
    record: Manifest,
    keys: list[str],
    results: list[Row],
    metadata: Row,
    report: str,
) -> Row:
    """Write a new comparison without changing any source evaluation."""
    now = datetime.now(UTC)
    key = uuid.uuid4().hex
    dest = reserve(component(experiment_dir, "comparisons"), now, "paired", key)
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
