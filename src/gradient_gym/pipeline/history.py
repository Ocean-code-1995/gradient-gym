"""Shared job history and replay projections."""

from pathlib import Path

from gradient_gym.artifacts.storage import ROOT, Row, events, read, run_path

TERMINAL = {"succeeded", "failed", "cancelled"}


def summary(path: Path) -> Row:
    """Reconstruct state from committed events."""
    req = read(path / "request.json")
    history = events(path)
    last = history[-1] if history else {}
    status = last.get("status", "running")
    return {
        "id": path.name,
        "action": req["action"],
        "profile": req["profile"],
        "name": req["recipe"]["experiment"]["name"],
        "status": status,
        "stage": last.get("stage", "queued"),
        "time": last.get("time", ""),
        "candidate": (path / "candidate").is_dir()
        and (path / "training.json").exists(),
        "prepared": (path / "prepared.json").exists(),
        "error": last.get("error"),
    }


def history() -> list[Row]:
    """List jobs newest first, ignoring non-job directories."""
    return sorted(
        [
            summary(p.parent)
            for p in ROOT.glob("*/request.json")
            if (p.parent / "events.sqlite").exists()
        ],
        key=lambda row: row["time"],
        reverse=True,
    )


def evaluation_path(path: Path) -> Path:
    """Resolve the immutable evaluation identity."""
    ref = read(path / "evaluation.json")
    return run_path(ref["run"]) / "evaluations" / path.name


def details(path: Path) -> Row:
    """Return compact browser data without raw training examples."""
    row = summary(path)
    if (path / "split-manifest.json").exists():
        data = read(path / "split-manifest.json")
        row["split"] = {k: len(v) for k, v in data.get("assignments", {}).items()}
        row["counts"] = data.get("counts", {})
    if (path / "evaluation.json").exists():
        result = evaluation_path(path) / "comparison.json"
        if result.exists():
            row["result"] = read(result)
    if (path / "training.json").exists():
        row["training"] = read(path / "training.json")
    if (path / "resolved.json").exists():
        row["resolved"] = read(path / "resolved.json")
    row["events"] = events(path)
    row["recipe"] = read(path / "request.json")["recipe"]
    return row


def cancel(path: Path) -> None:
    """Request cancellation; only the worker may mark it cancelled."""
    if summary(path)["status"] in TERMINAL:
        raise ValueError("Job already finished")
    (path / "cancel").touch()
