"""Portable exports and independent evaluation records."""

import json
import uuid
from datetime import UTC, datetime
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from .layout import file
from .manifest import Manifest, inventory, load_manifest
from .metrics import metric_table
from .storage import Row, atomic_text, digest, events, read, save


def parquet(path: Path, rows: list[Row]) -> None:
    """Verify row count before replacing a complete table."""
    fields = sorted({k for row in rows for k in row})
    table = pa.Table.from_pylist([{k: row.get(k) for k in fields} for row in rows])
    _write_table(path, table.replace_schema_metadata({"schema_version": "1.0"}))


def _write_table(path: Path, table: pa.Table) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix("." + uuid.uuid4().hex)
    pq.write_table(table, temp)
    if pq.read_metadata(temp).num_rows != table.num_rows:
        raise ValueError("Incomplete analytical export")
    temp.replace(path)


def journal(path: Path) -> list[Row]:
    """Export ordered committed observations."""
    rows = events(path, internal=True)
    atomic_text(
        path / "logs/events.jsonl",
        "".join(json.dumps(row, allow_nan=False) + "\n" for row in rows),
    )
    return rows


def seal_evaluation(
    path: Path,
    folder: Path,
    *,
    origin: str | None = None,
    bootstrap: tuple[int, int] | None = None,
) -> None:
    """Publish a child inventory without changing the parent."""
    if (folder / "manifest.json").exists():
        return
    meta = read(folder / "identity.json")
    parent = load_manifest(path)
    info = read(folder / "protocol.json")
    if origin is None:
        origin = "baseline" if (folder / "base.json").exists() else "unknown"
    if (folder / "comparison.json").exists():
        result = read(folder / "comparison.json")
        if result["protocol"] != info:
            raise ValueError("Comparison protocol does not match evaluation")
        origin = result.get("origin", "paired")
        if "bootstrap_draws" in result and "bootstrap_seed" in result:
            bootstrap = result["bootstrap_draws"], result["bootstrap_seed"]
        parquet(
            folder / "task_scores.parquet",
            [
                dict(row, evaluation_id=meta["id"], run_id=parent.run_id)
                for row in result["tasks"]
            ],
        )
    metadata: Row = {"protocol": digest(info), "origin": origin}
    if bootstrap is not None:
        metadata["bootstrap_draws"], metadata["bootstrap_seed"] = bootstrap
    record = Manifest(
        run_id=parent.run_id,
        experiment_id=parent.experiment_id,
        experiment=parent.experiment,
        run_name=parent.run_name,
        evaluation_id=meta["id"],
        created_at=datetime.fromisoformat(meta["created_at"]),
        completed_at=datetime.now(UTC),
        status="succeeded",
        artifacts=inventory(folder),
        metadata=metadata,
    )
    save(folder / "manifest.json", record.model_dump(mode="json"))


def export(path: Path, record: Manifest, rows: list[Row]) -> None:
    """Build derived metadata from observed events and actual outputs."""
    errors = [r for r in rows if r.get("error")]
    if errors:
        atomic_text(
            path / "logs/errors.jsonl", "".join(json.dumps(r) + "\n" for r in errors)
        )
    points = metric_table(rows)
    if points.num_rows:
        _write_table(path / "training/metrics.parquet", points)
    hardware = path / "environment/hardware.json"
    measured = [r for r in rows if "device" in r]
    if measured:
        record.metadata["device"] = measured[-1]["device"]
        save(
            hardware,
            {**(read(hardware) if hardware.exists() else {}), "observations": measured},
        )
    training = file(path, "training.json")
    if training.exists():
        perf = read(training)
        record.metadata["performance"] = perf
        save(
            path / "checkpoints/manifest.json",
            {
                "digest": perf.get("candidate_digest"),
                "retained": file(path, "candidate").is_dir(),
            },
        )
    times: Row = {}
    for row in rows:
        stage = times.setdefault(row["stage"], {"first_event": row["time"]})
        stage["last_event"] = row["time"]
        if "stage_seconds" in row:
            stage["elapsed_seconds"] = row["stage_seconds"]
    record.metadata["stages"] = times
    save(path / "summary.json", record.model_dump(mode="json", exclude={"artifacts"}))
    atomic_text(
        path / "README.md",
        f"# {record.experiment} · {record.run_name}\n\n{record.status} · {record.created_at.isoformat()} · {len(points)} metric records\n\nRun: {record.run_id}\n\nSee manifest.json for provenance and logs/events.jsonl for observations.\n",
    )
