"""Shared job history and replay projections."""

from contextlib import suppress
from pathlib import Path

from gradient_gym.artifacts.layout import (
    component,
    discover,
    evaluation_dir,
    file,
    identity,
    locate,
)
from gradient_gym.artifacts.manifest import load_manifest
from gradient_gym.artifacts.storage import ROOT, Row, digest, events, read
from gradient_gym.config.models.recipe import Recipe
from gradient_gym.execution.contracts import Performance

from .benchmark_models import model_label
from .eligibility import available_actions

TERMINAL = {"succeeded", "failed", "cancelled", "interrupted"}


def comparison_summary(path: Path, req: Row) -> Row | None:
    """Describe both roles for history, including earlier course and local evaluations."""
    if (
        req.get("action") not in ("evaluate", "fresh", "evaluation")
        and not (path / "evaluation.json").is_file()
    ):
        return None
    if (path / "benchmark.json").is_file() or (path / "remote.json").is_file():
        data = read(
            component(
                path,
                "benchmark.json"
                if (path / "benchmark.json").exists()
                else "remote.json",
            )
        )
        if d := data.get("design"):
            return {
                "reference": d["reference"]["label"],
                "candidate": d["candidate"]["label"],
                "reference_id": d["reference"]["id"],
                "candidate_id": d["candidate"]["id"],
                "protocol": "MBPP Standard · "
                + ("Quick" if req["profile"] == "quick" else "Full"),
            }
    cfg = req["recipe"]
    return {
        "reference": cfg["model"]["name"].split("/")[-1] + " · Original base",
        "candidate": model_label(cfg),
        "reference_id": "",
        "candidate_id": req.get("source") or identity(path),
        "protocol": "Fundamentals"
        if req["action"] == "evaluation"
        else "Local · " + req["profile"],
    }


def summary(path: Path) -> Row:
    """Reconstruct state from committed events."""
    req = read(path / "request.json")
    if not isinstance(req.get("recipe"), dict):
        raise ValueError("Missing run recipe")
    manifest = load_manifest(path).model_dump(mode="json")
    status = manifest["status"]
    history = events(path) if status == "running" else []
    last = history[-1] if history else {}
    score = protocol = None
    analysis_summary = None
    if status == "succeeded" and (path / "evaluation.json").exists():
        try:
            folder = evaluation_path(path)
            if load_manifest(folder).metadata.get("origin") == "course":
                from gradient_gym.analysis.evidence import course_evidence

                evidence = course_evidence(
                    read(component(folder, "course.json")),
                    read(component(folder, "protocol.json")),
                )
                score = evidence.sft
                analysis_summary = {
                    "source": "aggregate",
                    "gain": evidence.gain_pp,
                    "interval": evidence.interval_pp,
                }
            elif (folder / "comparison.json").exists():
                result = read(component(folder, "comparison.json"))
                score = result["sft"]
                protocol = digest(result["protocol"])
                analysis_summary = {
                    "source": "task-level",
                    "gain": result["gain_pp"],
                    "interval": result["interval_pp"],
                }
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass
    comparison = None
    label = None
    with suppress(OSError, ValueError, KeyError, TypeError, AttributeError):
        comparison = comparison_summary(path, req)
        if req["action"] in ("training", "run", "resume"):
            label = model_label(req["recipe"])
    return {
        "comparison": comparison,
        "model_label": label,
        "experiment_id": manifest["experiment_id"],
        "checkpoint_name": req["recipe"].get("artifacts", {}).get("checkpoint_name"),
        "training_parent": (req["recipe"].get("model", {}).get("parent") or {}).get(
            "run_id"
        ),
        "analysis_summary": analysis_summary,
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
    rows = []
    for path in discover(root):
        if not (path / "request.json").exists():
            continue
        try:
            rows.append(summary(path))
        except (ValueError, TypeError, KeyError):
            # A damaged request cannot supply a dashboard recipe. Its sealed
            # failure remains available through the artifact reader and status.
            if load_manifest(path).status != "failed":
                raise
    return sorted(rows, key=lambda row: row["time"], reverse=True)


def evaluation_path(path: Path) -> Path:
    """Resolve the immutable evaluation identity."""
    ref = read(path / "evaluation.json")
    root = path.parents[3]
    key = identity(path)
    owner = path if ref["run"] == key else locate(ref["run"], root)
    return evaluation_dir(owner, key)


def _optional_record(path: Path, name: str) -> Row:
    """Keep the action diagnostics visible when an archived file is unreadable."""
    try:
        value = read(file(path, name))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def details(path: Path) -> Row:
    """Return compact browser data without raw training examples."""
    row = summary(path)
    if (path / "remote.json").exists():
        row["remote"] = read(path / "remote.json")
        if row["remote"].get("stage") == "training":
            from gradient_gym.execution.capabilities import remote_issues

            row["course_blocker"] = " ".join(
                issue["reason"]
                for issue in remote_issues(
                    Recipe.model_validate(row["remote"]["recipe"]), row["profile"]
                )["evaluation"]
            )
    if data := _optional_record(path, "split-manifest.json"):
        groups, counts = data.get("assignments"), data.get("counts", {})
        if isinstance(groups, dict) and all(
            isinstance(v, list) for v in groups.values()
        ):
            row["split"] = {k: len(v) for k, v in groups.items()}
        if isinstance(counts, dict) and all(type(v) is int for v in counts.values()):
            row["counts"] = counts
    if (path / "evaluation.json").exists():
        try:
            result = evaluation_path(path) / "comparison.json"
        except (OSError, ValueError):
            row["error"] = "Missing evaluation source"
            result = path / "missing"
        if result.exists():
            row["result"] = read(result)
    if training := _optional_record(path, "training.json"):
        with suppress(ValueError):
            row["training"] = Performance.model_validate(training).model_dump(
                exclude_unset=True
            )
    if adapter := _optional_record(path, "adapter.json"):
        row["adapter"] = adapter
    if resolved := _optional_record(path, "resolved.json"):
        with suppress(ValueError):
            row["resolved"] = Recipe.model_validate(resolved).model_dump()
    if row.get("remote", {}).get("design"):
        row["design"] = row["remote"]["design"]
    elif component(path, "benchmark.json").is_file():
        row["design"] = read(component(path, "benchmark.json"))["design"]
    row["events"] = events(path)
    request = read(path / "request.json")
    row["recipe"] = request["recipe"]
    row["actions"] = available_actions(path, request)
    return row


def cancel(path: Path) -> None:
    """Request cancellation; only the worker may mark it cancelled."""
    if summary(path)["status"] in TERMINAL:
        raise ValueError("Job already finished")
    remote = (path / "remote.json").exists()
    if (
        not remote
        and read(path / "request.json")["recipe"]["execution"]["provider"]
        == "huggingface"
    ):
        raise ValueError("Missing remote state; inspect Jobs manually")
    if remote:
        from gradient_gym.execution.providers.huggingface import client

        from .remote import sync

        sync(client(), path, cancel=True)
    else:
        (path / "cancel").touch()
