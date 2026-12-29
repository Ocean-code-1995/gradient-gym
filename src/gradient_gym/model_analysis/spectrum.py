"""Rank projection matrices using QuixiAI Spectrum 22f02ca95cd26a84966e14db60badd2744434f10."""

import math
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from gradient_gym.artifacts.storage import Row, digest, read, save

SCORER = "22f02ca95cd26a84966e14db60badd2744434f10"
PROJECTION = re.compile(
    r"model\.layers\.(\d+)\.(?:self_attn\.([qkvo]_proj)|mlp\.((?:gate|up|down)_proj))\.weight"
)


class Scan(BaseModel):
    """Limit browser scans to already cached, immutable Qwen snapshots."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    model: Literal["Qwen/Qwen3-1.7B", "Qwen/Qwen3-0.6B"] = "Qwen/Qwen3-1.7B"
    revision: str = Field(pattern="^[a-f0-9]{40}$")
    device: Literal["cpu", "cuda", "mps"] = "cpu"
    limit_mib: int = Field(default=1024, ge=1, le=8192)


def score(weight: Any) -> float:
    """Compute normalized SNR for one nondegenerate 2D projection in FP32."""
    import torch

    m, n = weight.shape
    s = torch.linalg.svdvals(weight.float())
    sigma = (torch.quantile(s, 0.75) - torch.quantile(s, 0.25)) / 1.349
    signal = s > sigma * (1 + math.sqrt(min(m, n) / max(m, n)))
    noise = s[~signal].sum().item() if (~signal).any() else 1.0
    if not noise or not s[0].item():
        raise ValueError("Degenerate projection: no finite SNR")
    value = float(s[signal].sum() / noise / s[0])
    if not math.isfinite(value):
        raise ValueError("Nonfinite SNR")
    return value


def inventory(folder: Path) -> tuple[list[Row], dict[str, Path]]:
    """Read headers and account for Qwen's tied embedding exactly once."""
    from safetensors import safe_open

    cfg = read(folder / "config.json")
    if cfg.get("model_type") != "qwen3":
        raise ValueError("Expected Qwen3 weights")
    index = folder / "model.safetensors.index.json"
    mapping = read(index)["weight_map"] if index.exists() else {}
    rows: list[Row] = []
    files: dict[str, Path] = {}
    for shard in sorted(set(mapping.values()) or {"model.safetensors"}):
        if not re.fullmatch(r"[\w.-]+\.safetensors", shard):
            raise ValueError("Invalid shard name")
        with safe_open(str(folder / shard), framework="pt", device="cpu") as weights:
            for name in weights.keys():
                if name in files or (mapping and mapping.get(name) != shard):
                    raise ValueError("Inconsistent shard index")
                files[name] = folder / shard
                if name == "lm_head.weight" and cfg.get("tie_word_embeddings"):
                    continue
                shape = weights.get_slice(name).get_shape()
                match = PROJECTION.fullmatch(name)
                family = (match[2] or match[3]) if match else None
                aliases = (
                    ["lm_head.weight"]
                    if name == "model.embed_tokens.weight"
                    and cfg.get("tie_word_embeddings")
                    else []
                )
                rows.append(
                    {
                        "name": name,
                        "shape": shape,
                        "count": math.prod(shape),
                        "block": int(match[1]) if match else None,
                        "family": family,
                        "aliases": aliases,
                    }
                )
    if (
        (mapping and files.keys() != mapping.keys())
        or "model.embed_tokens.weight" not in files
        or (not cfg.get("tie_word_embeddings") and "lm_head.weight" not in files)
    ):
        raise ValueError("Incomplete model snapshot")
    for i in range(cfg["num_hidden_layers"]):
        if len([r for r in rows if r["block"] == i]) != 7:
            raise ValueError(f"Incomplete projections in block {i}")
    return sorted(rows, key=lambda r: r["name"]), files


def catalog(root: Path) -> Path:
    """Resolve analysis storage without following an output alias symlink."""
    target = root / "analyses"
    if target.is_symlink():
        raise ValueError("Unsafe analysis directory")
    return target


def reopen(root: Path, key: str) -> Row:
    """Verify an immutable analysis before displaying or reusing scores."""
    if not re.fullmatch("[0-9a-f]{64}", key):
        raise ValueError("Invalid analysis ID")
    path = catalog(root) / f"{key}.json"
    if path.is_symlink():
        raise ValueError("Unsafe analysis path")
    data: Row = read(path)
    if (
        digest(data["identity"]) != key
        or data["id"] != key
        or digest(data["modules"]) != data["checksum"]
    ):
        raise ValueError("Damaged analysis")
    return data


def analyze(
    root: Path, request: Scan, progress: Callable[[int, int], None] | None = None
) -> Row:
    """Stream cached weights through a bounded scanner without launching training."""
    from huggingface_hub import snapshot_download

    from gradient_gym.artifacts.layout import exclusive
    from gradient_gym.models.library import source

    with exclusive(root):
        local = source(request.model, request.revision, root)
        if local != request.model:
            return scan_snapshot(root, request, Path(local), progress)
    folder = Path(
        snapshot_download(
            request.model, revision=request.revision, local_files_only=True
        )
    )
    return scan_snapshot(root, request, folder, progress)


def scan_snapshot(
    root: Path,
    request: Scan,
    folder: Path,
    progress: Callable[[int, int], None] | None = None,
) -> Row:
    """Publish only a completed scan; progress callbacks may cancel between matrices."""
    import time

    import torch
    from safetensors import safe_open

    start = time.monotonic()
    rows, files = inventory(folder)
    identity = {
        **request.model_dump(),
        "scorer": SCORER,
        "dtype": "float32",
        "inventory": digest(rows),
        "torch": str(torch.__version__),
    }
    key = digest(identity)
    path = catalog(root) / f"{key}.json"
    if path.exists():
        return reopen(root, key)
    device = request.device
    score(torch.eye(2, device=device))
    eligible = [r for r in rows if r["family"]]
    if (
        not eligible
        or max(r["count"] for r in eligible) * 24 > request.limit_mib * 1024**2
    ):
        raise ValueError(
            "Insufficient estimated scan workspace; review matrix size and memory limit"
        )
    for i, r in enumerate(eligible):
        if progress:
            progress(i, len(eligible))
        with safe_open(str(files[r["name"]]), framework="pt", device="cpu") as weights:
            r["snr"] = score(weights.get_tensor(r["name"]).to(device))
    for family in {r["family"] for r in eligible}:
        group = sorted(
            (r for r in eligible if r["family"] == family),
            key=lambda r: (-r["snr"], r["name"]),
        )
        for rank, r in enumerate(group, 1):
            r["rank"] = rank
    result: Row = {
        "id": key,
        "identity": identity,
        "modules": rows,
        "checksum": digest(rows),
        "seconds": time.monotonic() - start,
    }
    save(path, result)
    return result
