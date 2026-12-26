"""Validate durable job receipts and import only portable measurements."""

import re
import shutil
import tempfile
from pathlib import Path
from typing import Any, Literal

from huggingface_hub.errors import EntryNotFoundError
from pydantic import BaseModel, ConfigDict, Field

from gradient_gym.artifacts.analytics import seal_evaluation
from gradient_gym.artifacts.layout import component, evaluation_dir, identity, locate
from gradient_gym.artifacts.manifest import fingerprint, load_manifest
from gradient_gym.artifacts.storage import (
    Row,
    atomic_text,
    emit,
    events,
    read,
    redact,
    save,
)
from gradient_gym.execution.launch import COURSE_COMMAND_V1
from gradient_gym.execution.providers.huggingface import private_model

from .quotes import pinned


class Observation(BaseModel):
    """Only recognized scalar fields may enter the local event stream."""

    model_config = ConfigDict(strict=True, allow_inf_nan=False, extra="forbid")
    version: Literal[1]
    id: int = Field(gt=0)
    run_id: str
    stage: Literal["probe", "training", "preflight"]
    time: str
    step: int | None = Field(None, ge=0)
    total: int | None = None
    loss: float | None = None
    eval_loss: float | None = None
    learning_rate: float | None = None
    grad_norm: float | None = None
    epoch: float | None = None
    train_samples_per_second: float | None = None
    device: str | None = None
    hardware: str | None = None
    precision: str | None = None
    detail: str | None = None
    vram: int | None = None


def ingest(path: Path, rows: list[Row], final: bool = False) -> bool:
    """Commit contiguous observations; leave gaps for the durable receipt."""
    key = identity(path)
    pending: dict[int, Observation] = {}
    for row in rows:
        try:
            point = Observation.model_validate(row)
        except ValueError:
            if final:
                raise
            continue
        if point.run_id != key:
            if final:
                raise ValueError("Foreign observation")
            continue
        if point.id in pending and point != pending[point.id]:
            raise ValueError("Duplicate conflict")
        pending[point.id] = point
    seen = {r["event_id"]: r for r in events(path) if "event_id" in r}
    if final and (
        set(pending) != set(range(1, len(pending) + 1))
        or not seen.keys() <= pending.keys()
    ):
        raise ValueError("Incomplete journal")
    cursor = len(seen) + 1
    for i, point in sorted(pending.items()):
        if i > cursor:
            return False
        if i < cursor and not final:
            continue
        values = point.model_dump(
            exclude_none=True, exclude={"version", "id", "run_id", "stage", "time"}
        )
        emit(
            path, point.stage, event_id=i, attempt=key, observed_at=point.time, **values
        )
        cursor = max(cursor, i + 1)
    return True


def validate_files(api: Any, plan: Row) -> int:
    """Verify pinned file metadata and large-file SHA256 without copying weights."""
    info = private_model(api, plan["repo"], pinned(plan["revision"]))
    files = plan["files"]
    weights = [n for n in files if n.endswith(".safetensors")]
    if not weights or "config.json" not in files:
        raise ValueError("Missing model files")
    entries = {f.rfilename: f for f in info.siblings}
    size = 0
    for name, expected in files.items():
        if not re.fullmatch(
            r"[\w.-]+\.(json|safetensors|jinja|txt|model)", name
        ) or not re.fullmatch("[a-f0-9]{64}", expected):
            raise ValueError("Invalid file reference")
        f = entries[name]
        if name in weights and (not f.lfs or f.lfs.sha256 != expected):
            raise ValueError("Weight digest mismatch")
        size += f.size
    return size


def course_report(path: Path, plan: Row, data: Row) -> None:
    """Preserve official summary; never infer task scores from aggregate data."""
    logs = data["logs"]
    compare = (
        next(
            line
            for line in reversed(logs)
            if line.startswith("[compare] /models/sft - /models/base:")
        )
        if any(
            line.startswith("[compare] /models/sft - /models/base:") for line in logs
        )
        else ""
    )
    scores = {
        name: float(score)
        for name, score in re.findall(
            r"\[eval\] RESULT /models/(base|sft): mean fraction of hidden tests passed = ([0-9.]+)",
            "\n".join(logs),
        )
    }
    if set(scores) != {"base", "sft"} or not all(0 <= v <= 1 for v in scores.values()):
        raise ValueError("Missing official scores")
    plan["scores"] = scores
    counts = re.search(r"better/worse/tied (\d+)/(\d+)/(\d+)", compare)
    if not counts or sum(map(int, counts.groups())) != 257:
        raise ValueError("Incomplete course result")
    # This digest, not the moving deployment default, identifies the audited script.
    known = (
        plan["course_sha"]
        == "f252460c40be0232f70cbb84737aa8d7066d2ccc63fbae640cf001beab63d403"
        and plan["course_revision"] == "65b2aa74e5b3e6bb1abaea2228ee7cdb3220a4c1"
        and data["command"] == COURSE_COMMAND_V1
    )
    owner = locate(plan["source"], path.parents[3])
    folder = evaluation_dir(owner, identity(path), True)
    save(
        folder / "protocol.json",
        {k: plan[k] for k in ("course_revision", "course_sha", "revision", "repo")}
        | {"command": data["command"], "tasks": 257}
        | (
            {"attempts": 3, "scoring_policy": "mbpp-all-tests-including-example-v1"}
            if known
            else {}
        ),
    )
    save(folder / "course.json", logs)
    atomic_text(
        folder / "report.md",
        "# Fundamentals · 257 tasks"
        + (
            " × 3 samples\n\nAll tests count, including the shown example."
            if known
            else ""
        )
        + "\n\n"
        + "\n".join("    " + line for line in logs)
        + "\n",
    )
    seal_evaluation(
        owner, folder, origin="course", bootstrap=(5000, 0) if known else None
    )
    save(
        path / "evaluation.json", {"run": identity(owner), "evaluation": identity(path)}
    )
    plan["comparison"] = compare


class ReceiptPending(Exception):
    """The output mount has not flushed both receipt files."""


def complete(api: Any, path: Path, plan: Row) -> None:
    """A completed job is not successful until its receipt validates."""
    if not api.bucket_info(plan["bucket"]).private:
        raise ValueError("Output bucket is not private")
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "result.json"
        try:
            api.download_bucket_files(
                plan["bucket"],
                [
                    ("output/result.json", target),
                    ("output/result.sha256", Path(tmp) / "sha256"),
                ],
                raise_on_missing_files=True,
            )
        except (EntryNotFoundError, FileNotFoundError) as exc:
            raise ReceiptPending from exc
        if fingerprint(target) != (Path(tmp) / "sha256").read_text().strip():
            raise ValueError("Receipt checksum mismatch")
        data = redact(read(target))
    if data["key"] != identity(path):
        raise ValueError("Wrong attempt")
    rows = data["events"]
    ingest(path, rows, True)
    if plan["stage"] == "evaluation":
        course_report(path, plan, data)
        return
    if not rows or not data["probe"]["Verified placement"].startswith("cuda"):
        raise ValueError("No verified CUDA")
    save(
        path / "environment/worker.json",
        {**data["probe"], "trl": data.get("trl"), "cuda": data.get("cuda")},
    )
    if plan["stage"] == "training":
        if plan["profile"] == "quick":
            for field, steps in [
                ("loss", range(1, 11)),
                ("eval_loss", range(2, 11, 2)),
            ]:
                if [r["step"] for r in rows if field in r] != list(steps):
                    raise ValueError("Incomplete Quick measurements")
        perf = data["metadata"]["training/performance.json"]
        if (
            not perf["weight_update"]
            or perf["steps"] <= 0
            or perf["seconds"] < 0
            or perf["parameters"] <= 0
        ):
            raise ValueError("Unverified training")
        plan.update(revision=data["revision"], files=data["files"])
        plan["size"] = validate_files(api, plan)
        for name in (
            "training/performance.json",
            "training/parameters.json",
            "data/split.json",
            "data/quality.json",
            "data/fingerprints.json",
            "data/dataset.json",
        ):
            save(component(path, name), data["metadata"][name])


def download(api: Any, path: Path) -> Path:
    """Explicit local materialization outside the sealed source record."""
    plan = read(path / "remote.json")
    if load_manifest(path).status != "succeeded" or plan["stage"] != "training":
        raise ValueError("Choose a verified training job")
    root = path.parents[3]
    size = validate_files(api, plan)
    dest = component(root, "downloads/" + identity(path))
    if dest.exists():
        raise ValueError("Download already exists")
    if shutil.disk_usage(root).free < size * 2:
        raise ValueError("Insufficient disk space")
    dest.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        for name, expected in plan["files"].items():
            f = api.hf_hub_download(
                repo_id=plan["repo"],
                filename=name,
                revision=plan["revision"],
                local_dir=tmp,
            )
            if fingerprint(Path(f)) != expected:
                raise ValueError("Checkpoint checksum mismatch")
        Path(tmp).rename(dest)
    return dest


def backfill(api: Any, plan: Row) -> list[Row]:
    """Retrieve flushed observations after log expiry or an interrupted worker."""
    if not api.bucket_info(plan["bucket"]).private:
        raise ValueError("Expected private bucket")
    with tempfile.TemporaryDirectory() as tmp:
        items = [
            (item.path, Path(tmp) / Path(item.path).name)
            for item in api.list_bucket_tree(
                plan["bucket"], prefix="output/", recursive=True
            )
            if re.fullmatch(r"output/event-\d{8}\.json", item.path)
        ]
        if items:
            api.download_bucket_files(
                plan["bucket"], items, raise_on_missing_files=True
            )
        return [read(local) for _, local in sorted(items)]
