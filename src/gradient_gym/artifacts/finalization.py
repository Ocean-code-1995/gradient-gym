"""Apply local retention and build the terminal manifest before publication."""

import shutil
import time
from datetime import UTC, datetime
from pathlib import Path

import yaml

from .layout import component, file
from .manifest import Manifest
from .redaction import redact
from .serialization import Row, atomic_text, read, save


def _request_metadata(path: Path, status: str) -> Row:
    """Preserve damaged request bytes while allowing failure publication."""
    try:
        request = component(path, "request.json")
        req = read(request) if request.exists() else {}
        keep = req.get("recipe", {}).get("artifacts", {}).get("save", {})
        if not isinstance(keep, dict):
            raise ValueError("Invalid retention settings")
        return req
    except (ValueError, AttributeError):
        if status != "failed":
            raise
        return {}


def prepare_manifest(
    path: Path, record: Manifest, status: str, values: Row, clock: float
) -> Manifest:
    """Apply local retention before the writer inventories remaining files.

    Explicit prepare actions keep their dataset. Removing a local candidate
    does not remove remote weights; any verified remote reference is recorded
    separately. Return the updated record for publication by the writer.
    """
    req = _request_metadata(path, status)
    recipe = req.get("recipe", {})
    keep = recipe.get("artifacts", {}).get("save", {})
    if not keep.get("prepared_dataset", True) and req.get("action") != "prepare":
        file(path, "prepared.json").unlink(missing_ok=True)
    candidate = file(path, "candidate")
    for name in ("adapter.partial", "candidate.partial"):
        partial = component(path, name)
        if partial.is_dir():
            shutil.rmtree(partial)
    if not keep.get("checkpoints", True) and component(path, "adapter").is_dir():
        shutil.rmtree(component(path, "adapter"))
    if not keep.get("checkpoints", True) and candidate.is_dir():
        shutil.rmtree(candidate)
    checkpoint = component(path, "checkpoints/manifest.json")
    perf = file(path, "training.json")
    if checkpoint.exists() or perf.exists():
        details = read(checkpoint) if checkpoint.exists() else {}
        if perf.exists():
            details.setdefault("digest", read(perf).get("candidate_digest"))
        details["retained"] = candidate.is_dir()
        if status == "succeeded" and "remote_checkpoint" in values:
            details["remote_reference"] = redact(values["remote_checkpoint"])
        save(checkpoint, details)
    resolved = file(path, "resolved.json")
    if resolved.exists():
        cfg = redact(read(resolved))
        atomic_text(component(path, "config/resolved.yaml"), yaml.safe_dump(cfg))
        record.metadata.update(
            {k: cfg[k] for k in ("model", "training", "data", "execution") if k in cfg}
        )
    record.metadata.update(
        redact(
            {
                "action": req.get("action", "import"),
                "profile": req.get("profile"),
                "retention": keep,
                **values,
            }
        )
    )
    record.completed_at = datetime.now(UTC)
    record.duration_seconds = (
        None if status == "interrupted" or not clock else time.monotonic() - clock
    )
    return Manifest.model_validate({**record.model_dump(), "status": status})
