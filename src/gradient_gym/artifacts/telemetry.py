"""Persist optional resource samples independently of lifecycle event cursors."""

import sqlite3
from contextlib import closing
from pathlib import Path

import pyarrow.parquet as pq

from gradient_gym.execution.resources import CADENCE, ResourceSample

from .analytics import parquet
from .layout import component, identity
from .manifest import load_manifest
from .serialization import Row, read, save


def append_sample(path: Path, sample: ResourceSample) -> None:
    """Commit one sample in the attempt directory while holding the monitor lock."""
    if load_manifest(path).status != "running":
        return
    with closing(sqlite3.connect(component(path, ".live/resources.sqlite"))) as db, db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS samples (at REAL, replica TEXT, payload TEXT, PRIMARY KEY(at,replica))"
        )
        db.execute(
            "INSERT OR IGNORE INTO samples VALUES(?,?,?)",
            (sample.at, sample.replica, sample.model_dump_json()),
        )


def _live(path: Path) -> list[ResourceSample]:
    target = component(path, ".live/resources.sqlite")
    if not target.exists():
        return []
    with closing(sqlite3.connect(target)) as db:
        return [
            ResourceSample.model_validate_json(row[0])
            for row in db.execute("SELECT payload FROM samples ORDER BY at,replica")
        ]


def summarize(samples: list[ResourceSample], start: float, end: float) -> Row:
    """Weight each observation by covered seconds; exclude gaps and separate replicas."""
    hosts: dict[str, list[ResourceSample]] = {}
    for sample in samples:
        hosts.setdefault(sample.replica, []).append(sample)
    result: Row = {}
    for replica, rows in hosts.items():
        cpu = covered = ram = 0.0
        devices: Row = {}
        for i, row in enumerate(rows):
            stop = rows[i + 1].at if i + 1 < len(rows) else end
            dt = max(0.0, min(stop, end, row.at + CADENCE) - max(row.at, start))
            cpu += dt * row.cpu
            covered += dt
            ram = max(ram, row.ram.used)
            for gpu in row.gpus:
                item = devices.setdefault(
                    gpu.device,
                    {
                        "covered_s": 0.0,
                        "idle_s": 0.0,
                        "mean_gpu": 0.0,
                        "mean_bytes": 0.0,
                        "peak_bytes": 0,
                    },
                )
                item["covered_s"] += dt
                item["idle_s"] += dt if gpu.utilization == 0 else 0
                item["mean_gpu"] += dt * gpu.utilization
                item["mean_bytes"] += dt * gpu.used
                item["peak_bytes"] = max(gpu.used, item["peak_bytes"])
        for item in devices.values():
            for name in ("mean_gpu", "mean_bytes"):
                item[name] = (
                    item[name] / item["covered_s"] if item["covered_s"] else None
                )
        result[replica] = {
            "count": len(rows),
            "covered_s": covered,
            "gap_s": max(0.0, end - start - covered),
            "mean_cpu": cpu / covered if covered else None,
            "peak_ram": ram,
            "devices": devices,
        }
    return result


def export_resources(path: Path) -> None:
    """Seal measured rows before inventory. Optional sampling cannot fail a model."""
    try:
        samples = _live(path)
        if not samples:
            return
        plan = read(component(path, "remote.json"))
        end = plan.get("resource_end", plan["observed"])
        start = min(samples[0].at, end - plan.get("elapsed_seconds", 0))
        key = identity(path)
        parquet(
            component(path, "telemetry/resources.parquet"),
            [
                dict(run_id=key, attempt=key, sequence=i, **s.model_dump())
                for i, s in enumerate(samples, 1)
            ],
        )
        save(
            component(path, "telemetry/summary.json"),
            {"cadence_s": CADENCE, "hosts": summarize(samples, start, end)},
        )
    except (OSError, ValueError, KeyError, sqlite3.Error, TypeError):
        return


def resources(path: Path, seconds: int = 0) -> Row:
    """Read only local samples, retaining gaps and bounding browser response size."""
    table = component(path, "telemetry/resources.parquet")
    summary = component(path, "telemetry/summary.json")
    sealed = load_manifest(path).status != "running"
    if sealed:
        rows = (
            pq.read_table(
                table, columns=["at", "replica", "cpu", "ram", "gpus"]
            ).to_pylist()
            if table.exists()
            else []
        )
    else:
        rows = [s.model_dump() for s in _live(path)]
    if rows and seconds:
        cutoff = rows[-1]["at"] - seconds
        rows = [r for r in rows if r["at"] >= cutoff]
    return {
        "samples": rows[-10000:],
        "truncated": len(rows) > 10000,
        "summary": read(summary) if sealed and summary.exists() else None,
    }
