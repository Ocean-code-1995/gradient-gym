"""Versioned file inventory and reproducibility metadata."""

import hashlib
import os
import platform
import subprocess
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from gradient_gym.config import child_environment

from .fingerprints import digest
from .layout import component
from .redaction import redact
from .serialization import Row, save


class Contract(BaseModel):
    """Require explicit schema changes."""

    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    schema_version: Literal["1.0"] = "1.0"


class Artifact(Contract):
    """Portable file reference."""

    path: str
    format: str
    size_bytes: int = Field(ge=0)
    sha256: str = Field(pattern="^[0-9a-f]{64}$")


class Manifest(Contract):
    """Identity and inventory for a run or derived record."""

    run_id: str = Field(pattern="^[a-f0-9]{32}$")
    experiment_id: str
    experiment: str
    run_name: str
    tags: list[str] = Field(default_factory=list)
    status: Literal["running", "succeeded", "cancelled", "failed", "interrupted"] = (
        "running"
    )
    created_at: AwareDatetime
    started_at: AwareDatetime | None = None
    completed_at: AwareDatetime | None = None
    duration_seconds: float | None = Field(default=None, ge=0)
    parent_run: str | None = None
    evaluation_id: str | None = None
    comparison_id: str | None = None
    metadata: Row = Field(default_factory=dict)
    artifacts: list[Artifact] = Field(default_factory=list)


def load_manifest(path: Path) -> Manifest:
    """Reject incompatible manifests instead of rewriting them."""
    return Manifest.model_validate_json(component(path, "manifest.json").read_bytes())


def fingerprint(path: Path) -> str:
    """Hash without materializing large checkpoints."""
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inventory(path: Path) -> list[Artifact]:
    """Exclude mutable working state and independent child records."""
    result = []
    for folder, dirs, names in os.walk(path):
        root = Path(folder)
        dirs[:] = [
            d
            for d in dirs
            if d not in {".live", "work", "evaluations", "candidate.partial"}
        ]
        for d in dirs:
            component(path, str((root / d).relative_to(path)))
        for name in names:
            rel = str((root / name).relative_to(path))
            if rel in {"manifest.json", "cancel"}:
                continue
            f = component(path, rel)
            result.append(
                Artifact(
                    path=rel,
                    format=f.suffix.lstrip(".") or "binary",
                    sha256=fingerprint(f),
                    size_bytes=f.stat().st_size,
                )
            )
    return sorted(result, key=lambda a: a.path)


def provenance(path: Path) -> None:
    """Record code and software without collecting environment variables."""

    def git(*args: str) -> str | None:
        """Read optional Git metadata without requiring a working checkout."""
        try:
            p = subprocess.run(
                ["git", *args],
                env=child_environment(),
                capture_output=True,
                text=True,
                check=False,
                timeout=4,
            )
            return p.stdout.strip() if not p.returncode else None
        except (OSError, subprocess.TimeoutExpired):
            return None

    status = git("status", "--porcelain", "--untracked-files=no")
    src = Path(__file__).parents[1]
    lock = src.parents[1] / "uv.lock"
    save(
        path / "environment/git.json",
        redact(
            {
                "sha": git("rev-parse", "HEAD"),
                "branch": git("branch", "--show-current"),
                "dirty": bool(status) if status is not None else None,
                "source_sha256": digest(
                    {str(f.relative_to(src)): fingerprint(f) for f in src.rglob("*.py")}
                ),
                "lock_sha256": fingerprint(lock) if lock.exists() else None,
            }
        ),
    )
    packages = {}
    for package in (
        "gradient-gym",
        "torch",
        "trl",
        "transformers",
        "datasets",
        "pyarrow",
    ):
        try:
            packages[package] = version(package)
        except PackageNotFoundError:
            pass
    save(
        path / "environment/software.json",
        {"python": sys.version, "platform": platform.platform(), "packages": packages},
    )
    save(
        path / "environment/hardware.json",
        {
            "architecture": platform.machine(),
            "cpu_count": os.cpu_count(),
            "ram_bytes": os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
            if "SC_PHYS_PAGES" in os.sysconf_names
            else None,
        },
    )
