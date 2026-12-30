"""UTC layout, safe paths and portable record identity."""

import fcntl
import json
import os
import re
import shutil
import subprocess
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from gradient_gym.config import child_environment

ROOT = Path(os.getenv("GG_HOME", "runs")).expanduser().resolve()


def slug(name: str) -> str:
    """Convert a display label to one safe component."""
    if "/" in name or "\\" in name or ".." in name:
        raise ValueError("Use a name, not a path")
    part = re.sub("[^a-z0-9]+", "-", name.lower()).strip("-")[:64]
    if not part:
        raise ValueError("Name must contain letters or digits")
    return part


def component(root: Path, relative: str) -> Path:
    """Reject traversal and symbolic links, including nested links."""
    p = Path(relative)
    if not p.parts or p.is_absolute() or ".." in p.parts:
        raise ValueError("Unsafe artifact path")
    for part in p.parts:
        root = root / part
        if root.is_symlink():
            raise ValueError("Symbolic links are not allowed in artifact paths")
    return root


def stamp(now: datetime, name: str, key: str, size: int = 8) -> str:
    """Render dates in UTC, never in the browser's local time."""
    if now.utcoffset() is None:
        raise ValueError("Expected an aware timestamp")
    return f"{now.astimezone(UTC):%Y-%m-%d/%H%M%S}_{slug(name)}_{uuid.UUID(key).hex[:size]}"


def reserve(base: Path, now: datetime, name: str, key: str) -> Path:
    """Reserve a new dated directory without replacing a sibling."""
    for size in range(8, 33, 4):
        dest = component(base, stamp(now, name, key, size))
        try:
            dest.mkdir(parents=True)
            return dest
        except FileExistsError:
            continue
    raise FileExistsError("Duplicate record identity")


@contextmanager
def exclusive(root: Path) -> Iterator[None]:
    """Serialize registration across independent CLI and HTTP processes."""
    root.mkdir(parents=True, exist_ok=True)
    with component(root, ".registry.lock").open("a") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        yield


def identity(path: Path) -> str:
    """Read the authoritative ID from the versioned manifest."""
    file = component(path, "manifest.json")
    data = json.loads(file.read_text())
    if data["schema_version"] != "1.0":
        raise ValueError("Unsupported manifest schema")
    return uuid.UUID(data["run_id"]).hex


def discover(root: Path) -> Iterator[Path]:
    """Discover only dated run manifests."""
    for f in root.glob("*/runs/????-??-??/*/manifest.json"):
        yield component(root, str(f.relative_to(root))).parent


def locate(key: str, root: Path = ROOT) -> Path:
    """Resolve IDs within a single storage namespace."""
    key = uuid.UUID(key).hex
    matches = [p for p in discover(root) if identity(p) == key]
    if len(matches) > 1:
        raise ValueError("Ambiguous run ID")
    if not matches:
        raise FileNotFoundError(f"Run {key} not found in selected root")
    return matches[0]


def run_path(key: str) -> Path:
    """Reject arbitrary filesystem paths from adapters."""
    return locate(key)


def file(path: Path, name: str) -> Path:
    """Map a logical artifact name to its checked path within the run."""
    mapping = {
        "prepared.json": "data/prepared.json",
        "dataset-report.json": "data/quality.json",
        "split-manifest.json": "data/split.json",
        "adapter.json": "training/adapter.json",
        "training.json": "training/performance.json",
        "candidate": "checkpoints/final",
        "resolved.json": "config/resolved.json",
        "events.sqlite": ".live/events.sqlite",
        "worker.log": ".live/worker.log",
        "pid.json": ".live/pid.json",
    }
    return component(path, mapping[name])


def evaluation_dir(
    path: Path, key: str, create: bool = False, now: datetime | None = None
) -> Path:
    """Find a child by full ID across dates, optionally reserving a new one.

    The parent owns the directory, but a later evaluation gets its own UTC
    creation date and inventory. Reservation alone does not seal a result.
    """
    key = uuid.UUID(key).hex
    base = component(path, "evaluations")
    for f in base.glob("????-??-??/*/identity.json"):
        if (
            json.loads(component(base, str(f.relative_to(base))).read_text())["id"]
            == key
        ):
            return f.parent
    if not create:
        raise FileNotFoundError(f"Evaluation {key} not found")
    child = reserve(base, now or datetime.now(UTC), "mbpp", key)
    (child / "identity.json").write_text(
        json.dumps({"id": key, "created_at": (now or datetime.now(UTC)).isoformat()})
    )
    return child


def check_destination(root: Path) -> tuple[int, str]:
    """Check the nearest existing directory and warn about unignored outputs."""
    dest = root
    while not dest.exists():
        dest = dest.parent
    if not dest.is_dir() or not os.access(dest, os.W_OK | os.X_OK):
        raise ValueError("Output directory is not writable")
    free = shutil.disk_usage(dest).free
    if not free:
        raise ValueError("Output filesystem is full")
    warning = ""
    if any((p / ".git").exists() for p in [dest, *dest.parents]):
        try:
            ignored = (
                subprocess.run(
                    [
                        "git",
                        "check-ignore",
                        "-q",
                        "--",
                        str(root / "example/runs/manifest.json"),
                    ],
                    env=child_environment(),
                    cwd=dest,
                    timeout=3,
                    check=False,
                ).returncode
                == 0
            )
        except (OSError, subprocess.TimeoutExpired):
            ignored = False
        if not ignored:
            warning = "Output may be tracked by Git. Choose an ignored directory."
    return free, warning
