"""Bound and seal optional training observations independently of loss events."""

import os
from pathlib import Path
from typing import Literal

import pyarrow as pa
import pyarrow.parquet as pq
from pydantic import BaseModel, ConfigDict, Field

from .layout import component
from .manifest import fingerprint, load_manifest
from .serialization import Row, atomic_text

NAME = "telemetry/optimization.parquet"
LIMIT = 524288
MAX = 512


class Tensor(BaseModel):
    """A single named parameter, counted once even with tied weights."""

    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    name: str = Field(max_length=256, pattern=r"^[\w.]+$")
    shape: list[int] = Field(max_length=8)
    status: Literal["frozen", "missing", "measured", "unsupported", "excluded"]
    rms: float | None = None
    contribution: float | None = None
    maximum: float | None = None
    zeros: float | None = None
    update_rms: float | None = Field(default=None, ge=0)
    relative_change: float | None = Field(default=None, ge=0)
    zero_denominator: Literal[True] | None = None
    precision: str | None = Field(default=None, max_length=32)
    sample_seed: int | None = None
    sample_size: int | None = Field(None, gt=0, le=4096)
    histogram: list[float] | None = Field(None, min_length=35, max_length=35)
    percentiles: list[float] | None = Field(None, min_length=4, max_length=4)


class Frame(BaseModel):
    """One applied update, or an end marker for coverage."""

    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    version: Literal[1] = 1
    run_id: str
    step: int = Field(ge=0)
    total: int = Field(gt=0)
    interval: int = Field(gt=0)
    rows: list[Tensor] = Field(max_length=1024)
    elapsed: float = Field(ge=0)
    dropped: int = Field(ge=0, default=0)


def record(path: Path, frame: Frame) -> None:
    """Publish atomic, idempotent frames under a fixed per-run bound."""
    body = frame.model_dump_json(exclude_none=True)
    if len(body.encode()) > LIMIT or frame.step > frame.total:
        raise ValueError("Invalid capture size or step")
    name = f"gradient-{frame.step:08d}.json"
    dest = component(path, ".live/" + name)
    if dest.exists():
        if dest.read_text() != body:
            raise ValueError("Conflicting observation")
        return
    files = list(dest.parent.glob("gradient-*.json"))
    if frame.step and (
        len(files) >= MAX
        or sum(f.stat().st_size for f in files) + len(body.encode()) > 64 * 1024**2
    ):
        raise ValueError("Capture budget reached")
    atomic_text(dest, body)
    if os.getenv("GG_EVENT_STREAM") == "/output":
        atomic_text(Path("/output") / name, body)


def live(path: Path) -> list[str]:
    """Read complete batches only."""
    return [
        component(path, ".live/" + f.name).read_text()
        for f in sorted(component(path, ".live").glob("gradient-*.json"))[: MAX + 1]
        if not f.is_symlink() and f.stat().st_size <= LIMIT
    ]


def seal(path: Path) -> None:
    """Seal optional observations before inventory without blocking core results."""
    try:
        if frames := live(path):
            dest = component(path, NAME)
            dest.parent.mkdir(exist_ok=True)
            pq.write_table(pa.table({"frame": frames}), dest)
    except (ValueError, OSError):
        return


def observations(path: Path) -> Row:
    """Read the live cache or the verified archive, never mix sources."""
    rec = load_manifest(path)
    if rec.status == "running":
        data = live(path)
    else:
        item = next((a for a in rec.artifacts if a.path == NAME), None)
        if not item:
            return {"frames": []}
        dest = component(path, NAME)
        if fingerprint(dest) != item.sha256:
            raise ValueError("Damaged optimization data")
        data = pq.read_table(dest)["frame"].to_pylist()
    frames = [Frame.model_validate_json(s) for s in data]
    return {
        "frames": [
            f.model_dump(exclude_none=True) for f in frames if f.run_id == rec.run_id
        ],
        "bytes": sum(len(s) for s in data),
    }
