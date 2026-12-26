"""Shared job history and replay projections."""

from pathlib import Path

from gradient_gym.artifacts.layout import (
    discover,
    evaluation_dir,
    file,
    identity,
    locate,
)
from gradient_gym.artifacts.manifest import load_manifest
from gradient_gym.artifacts.storage import ROOT, Row, digest, events, read

TERMINAL = {"succeeded", "failed", "cancelled", "interrupted"}


def summary(path: Path) -> Row:
    """Reconstruct state from committed events."""
    req = read(path / "request.json")
    manifest = load_manifest(path).model_dump(mode="json")
    status = manifest["status"]
    history = events(path) if status == "running" else []
    last = history[-1] if history else {}
    score = protocol = None
    if status == "succeeded" and (path / "evaluation.json").exists():
        try:
            result = read(evaluation_path(path) / "comparison.json")
            score = result["sft"]
            protocol = digest(result["protocol"])
        except (OSError, ValueError, KeyError):
            pass
    return {
        "score": score,
        "protocol": protocol,
        "seconds": manifest.get("metadata", {}).get("performance", {}).get("seconds"),
        "device": next(
            (r["device"] for r in history if "device" in r),
            manifest.get("metadata", {}).get("device"),
        ),
        "created": manifest["created_at"],
        "label": manifest["run_name"],
        "tags": manifest["tags"],
        "method": req["recipe"]["training"]["method"],
        "source": req.get("source"),
        "id": identity(path),
        "action": req["action"],
        "profile": req["profile"],
        "name": req["recipe"]["experiment"]["name"],
        "status": status,
        "stage": last.get("stage", "queued" if status == "running" else status),
        "time": last.get("time", manifest.get("completed_at") or ""),
        "candidate": (file(path, "candidate")).is_dir()
        and (file(path, "training.json")).exists(),
        "prepared": (file(path, "prepared.json")).exists(),
        "error": last.get("error", manifest.get("metadata", {}).get("error")),
    }


def history(root: Path = ROOT) -> list[Row]:
    """List jobs newest first, ignoring non-job directories."""
    return sorted(
        [summary(p) for p in discover(root) if (p / "request.json").exists()],
        key=lambda row: row["time"],
        reverse=True,
    )


def evaluation_path(path: Path) -> Path:
    """Resolve the immutable evaluation identity."""
    ref = read(path / "evaluation.json")
    root = path.parents[3]
    key = identity(path)
    owner = path if ref["run"] == key else locate(ref["run"], root)
    return evaluation_dir(owner, key)


def details(path: Path) -> Row:
    """Return compact browser data without raw training examples."""
    row = summary(path)
    if (path / "remote.json").exists():
        row["remote"] = read(path / "remote.json")
    if (file(path, "split-manifest.json")).exists():
        data = read(file(path, "split-manifest.json"))
        row["split"] = {k: len(v) for k, v in data.get("assignments", {}).items()}
        row["counts"] = data.get("counts", {})
    if (path / "evaluation.json").exists():
        try:
            result = evaluation_path(path) / "comparison.json"
        except (OSError, ValueError):
            row["error"] = "Missing evaluation source"
            result = path / "missing"
        if result.exists():
            row["result"] = read(result)
    if (file(path, "training.json")).exists():
        row["training"] = read(file(path, "training.json"))
    if (file(path, "resolved.json")).exists():
        row["resolved"] = read(file(path, "resolved.json"))
    row["events"] = events(path)
    row["recipe"] = read(path / "request.json")["recipe"]
    return row


def cancel(path: Path) -> None:
    """Request cancellation; only the worker may mark it cancelled."""
    if summary(path)["status"] in TERMINAL:
        raise ValueError("Job already finished")
    if (path / "remote.json").exists():
        from gradient_gym.execution.providers.huggingface import client

        from .remote import sync

        sync(client(), path, cancel=True)
    else:
        (path / "cancel").touch()
