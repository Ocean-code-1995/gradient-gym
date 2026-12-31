"""Bind archived Standard evaluations to the generation receipt, never to live software."""

import re
from pathlib import Path

from gradient_gym.artifacts.layout import component, locate
from gradient_gym.artifacts.manifest import load_manifest
from gradient_gym.artifacts.storage import Row, read

from .benchmark_design import _PREVIOUS
from .eligibility import _sealed_json

# Recorded migration to memory-limit diagnostics. Generation code, dependencies
# and test selection are unchanged. Do not substitute the current checkout.
_MIGRATED = (
    "3c80cae652ed225b0d2cfacd4848f3ffeb9ca1f4f3e24b67634a5b27b6f0e25c",
    "b71c6f23367f0e74a3f7795e807a6b12fe538e62b8e6feeeed530fd8669b04ba",
    "bdfa405d254b7965e33a3acdf9367bbef8d7e8d78579e6600def592334270add",
)


def check_migration(original: Row, scored: Row) -> None:
    """Accept unchanged scoring or exactly the recorded two-sided migration."""
    if original == scored:
        return
    protocol = original["protocol"]
    old = protocol["software"]
    new = [*_MIGRATED[:2], *old[2:6], _MIGRATED[2]]
    if (
        original.get("reuse")
        or len(old) != 7
        or old != [*_PREVIOUS[:2], *old[2:6], _PREVIOUS[2]]
        or scored
        != {
            **original,
            "protocol": {**protocol, "generation_software": old, "software": new},
        }
    ):
        raise ValueError("Unrecognized scoring migration")


def _sealed(path: Path, name: str) -> Row:
    return _sealed_json(path, component(path, name), load_manifest(path))


def archived_design(path: Path, folder: Path) -> Row:
    """Check the sealed job, child, parent and original request before matching models."""
    job = load_manifest(path)
    if "models.json" not in {a.path for a in load_manifest(folder).artifacts}:
        raise ValueError("Missing sealed model design")
    scored = read(component(folder, "models.json"))
    protocol = read(component(folder, "protocol.json"))
    request = _sealed(path, "request.json")
    expected = scored["candidate"]["id"] if scored["candidate"].get("group") else None
    if (
        request.get("source") != expected
        or job.parent_run != expected
        or scored["protocol"] != protocol
        or protocol["reference"] != scored["reference"]
    ):
        raise ValueError("Wrong evaluation lineage")
    plan = _sealed(
        path, "benchmark.json" if (path / "benchmark.json").exists() else "remote.json"
    )
    if "replay_of" not in plan:
        if plan["design"] != scored or plan["key"] != job.run_id:
            raise ValueError("Changed benchmark design")
        return scored
    key = plan["replay_of"]
    origin = locate(key, path.parents[3])
    source = load_manifest(origin)
    generation = _sealed(
        origin, "remote.json" if (origin / "remote.json").exists() else "benchmark.json"
    )
    if (
        source.status not in {"failed", "cancelled", "interrupted"}
        or source.parent_run != expected
        or source.experiment_id != job.experiment_id
        or source.run_id != key
        or plan["key"] != key
        or generation["key"] != key
        or "replay_of" in generation
        or _sealed(origin, "request.json") != request
        or not re.fullmatch("[a-f0-9]{64}", plan["receipt_digest"])
        or any(plan[k] != generation[k] for k in ("design", "receipt_digest"))
    ):
        raise ValueError("Changed scoring source")
    check_migration(generation["design"], scored)
    return scored
