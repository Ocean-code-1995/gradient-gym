"""Validate durable job receipts and import only portable measurements."""

import re
import shutil
import tempfile
from pathlib import Path

from gradient_gym.artifacts.events.observation import Observation
from gradient_gym.artifacts.layout import component, identity
from gradient_gym.artifacts.manifest import fingerprint, load_manifest
from gradient_gym.artifacts.storage import (
    Row,
    emit,
    events,
    read,
    redact,
    save,
)
from gradient_gym.evaluation.course import course_report
from gradient_gym.execution.contracts import validate_receipt
from gradient_gym.execution.providers.contracts import Services

from .quotes import pinned


def ingest(path: Path, rows: list[Row], final: bool = False) -> bool:
    """Import contiguous observations without treating a live gap as failure.

    The durable receipt supplies missing measurements. Event IDs belong to
    the journal, not to rows projected into a training metrics table.
    """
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


def validate_files(api: Services, plan: Row) -> int:
    """Verify pinned file metadata and large-file SHA256 without copying weights."""
    entries = api.repository.files(plan["repo"], pinned(plan["revision"]))
    files = plan["files"]
    weights = [n for n in files if n.endswith(".safetensors")]
    if not weights or "config.json" not in files:
        raise ValueError("Missing model files")

    size = 0
    for name, expected in files.items():
        if not re.fullmatch(
            r"[\w.-]+\.(json|safetensors|jinja|txt|model)", name
        ) or not re.fullmatch("[a-f0-9]{64}", expected):
            raise ValueError("Invalid file reference")
        f = entries[name]
        if name in weights and f.sha256 != expected:
            raise ValueError("Weight digest mismatch")
        size += f.size
    return size


class ReceiptPending(Exception):
    """The output mount has not flushed both receipt files."""


def complete(api: Services, path: Path, plan: Row) -> None:
    """Validate the durable receipt before importing a completed job.

    Provider completion alone does not establish local success. Validate
    stage-specific evidence and preserve the approved revision and schedule.
    """
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "result.json"
        try:
            api.transfers.receipt(plan["bucket"], Path(tmp))
        except FileNotFoundError as exc:
            raise ReceiptPending from exc
        if fingerprint(target) != (Path(tmp) / "sha256").read_text().strip():
            raise ValueError("Receipt checksum mismatch")
        if plan.get("design"):
            from .benchmark_run import stage_remote

            stage_remote(path, plan, read(target), api)
            return
        data = redact(read(target))
    validate_receipt(plan, data)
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
        plan.update(revision=data["revision"], files=data["files"])
        plan["size"] = validate_files(api, plan)
        if plan["recipe"]["training"]["selection"]["strategy"] == "lora":
            from .adapter_files import check_adapter, verify_private

            report = check_adapter(plan, data["metadata"])
            verify_private(api, plan, report)
            save(path / "training/adapter.json", report)
            plan["adapter_bytes"] = report["adapter_bytes"]
        for name in (
            "training/performance.json",
            "training/parameters.json",
            "data/split.json",
            "data/quality.json",
            "data/fingerprints.json",
            "data/dataset.json",
        ):
            save(component(path, name), data["metadata"][name])


def download(api: Services, path: Path, *, adapter: bool = False) -> Path:
    """Explicit local materialization outside the sealed source record."""
    plan = read(path / "remote.json")
    if load_manifest(path).status != "succeeded" or plan["stage"] != "training":
        raise ValueError("Choose a verified training job")
    root = path.parents[3]
    size = validate_files(api, plan)
    files = plan["files"]
    if adapter:
        from .adapter_files import verify_private

        if not plan.get("adapter_bytes"):
            raise ValueError("No verified adapter")
        report = read(component(path, "training/adapter.json"))
        verify_private(api, plan, report)
        files = {"adapter/" + name: h for name, h in report["files"].items()}
        size = plan["adapter_bytes"]
    dest = component(
        root, "downloads/" + identity(path) + ("-adapter" if adapter else "")
    )
    if dest.exists():
        raise ValueError("Download already exists")
    if shutil.disk_usage(root).free < size * 2:
        raise ValueError("Insufficient disk space")
    dest.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        for name, expected in files.items():
            f = api.repository.download(plan["repo"], name, plan["revision"], Path(tmp))
            if fingerprint(Path(f)) != expected:
                raise ValueError("Checkpoint checksum mismatch")
        (Path(tmp) / "adapter" if adapter else Path(tmp)).rename(dest)
    return dest


def backfill(api: Services, plan: Row) -> list[Row]:
    """Retrieve flushed observations after log expiry or an interrupted worker."""
    with tempfile.TemporaryDirectory() as tmp:
        return [
            read(local) for local in api.transfers.journal(plan["bucket"], Path(tmp))
        ]
