"""Shared job history and replay projections."""

from pathlib import Path

from gradient_gym.artifacts.layout import (
    discover,
    evaluation_dir,
    file,
    identity,
    locate,
)
from gradient_gym.artifacts.storage import ROOT, Row, digest, events, read
from gradient_gym.config.models.recipe import Recipe

TERMINAL = {"succeeded", "failed", "cancelled", "interrupted"}


def summary(path: Path) -> Row:
    """Reconstruct state from committed events."""
    req = read(path / "request.json")
    manifest = read(path / "manifest.json") if (path / "manifest.json").exists() else {}
    history = [] if manifest and manifest["status"] != "running" else events(path)
    last = history[-1] if history else {}
    status = last.get("status", "running")
    if manifest:
        status = manifest["status"] if manifest["status"] != "running" else "running"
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
        "created": manifest.get("created_at")
        or (history[0]["time"] if history else ""),
        "label": manifest.get("run_name", req["action"]),
        "tags": manifest.get("tags", []),
        "method": req["recipe"]["training"]["method"],
        "legacy": not manifest,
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
    root = path.parents[3] if (path / "manifest.json").exists() else path.parent
    key = identity(path)
    owner = path if ref["run"] == key else locate(ref["run"], root)
    return evaluation_dir(owner, key)


def details(path: Path) -> Row:
    """Return compact browser data without raw training examples."""
    row = summary(path)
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
        row["resolved"] = Recipe.model_validate(
            read(file(path, "resolved.json"))
        ).model_dump()
    row["events"] = events(path)
    row["recipe"] = Recipe.model_validate(
        read(path / "request.json")["recipe"]
    ).model_dump()
    return row


def cancel(path: Path) -> None:
    """Request cancellation; only the worker may mark it cancelled."""
    if summary(path)["status"] in TERMINAL:
        raise ValueError("Job already finished")
    (path / "cancel").touch()
