"""Versioned, separately inventoried post-hoc analysis records."""

from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from .layout import component, reserve
from .manifest import Manifest, inventory, load_manifest
from .serialization import Row, atomic_text, save


def publish_statistics(path: Path, result: Row) -> str:
    """Publish the manifest last, outside both sealed input inventories."""
    now = datetime.now(UTC)
    job = load_manifest(path)
    key = uuid4().hex
    dest = reserve(component(path.parents[2], "analyses"), now, "statistics", key)
    save(dest / "analysis.json", result)
    atomic_text(dest / "report.md", result["markdown"])
    record = Manifest(
        run_id=job.run_id,
        experiment=job.experiment,
        experiment_id=job.experiment_id,
        run_name="statistics",
        comparison_id=key,
        created_at=now,
        completed_at=datetime.now(UTC),
        status="succeeded",
        artifacts=inventory(dest),
        metadata={
            k: result[k]
            for k in ("version", "source_sha256", "evaluation_id", "protocol_sha256")
        },
    )
    save(dest / "manifest.json", record.model_dump(mode="json"))
    return str(dest.relative_to(path.parents[3]))
