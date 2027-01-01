"""Estimate optimizer movement at stable coordinates, never from the learning rate."""

import math
from typing import Any

import torch

from gradient_gym.artifacts.storage import Row
from gradient_gym.config.models.diagnostics import DiagnosticsConfig

from .distributions import coordinates


@torch.no_grad()
def snapshot(
    model: Any, rows: list[Row], policy: DiagnosticsConfig
) -> list[tuple[Row, Any, Any, Any]]:
    """Gather independent pre-update samples; take does not alias storage."""
    params = dict(model.named_parameters())
    samples = []
    for row in rows:
        name = row["name"]
        if row["status"] != "measured" or not policy.samples(name):
            continue
        p = params[name]
        indices = coordinates(name, p, policy)
        row.update(
            sample_size=indices.numel(),
            sample_seed=policy.sample_seed,
            precision=str(p.dtype),
        )
        samples.append((row, p, indices, torch.take(p, indices).float()))
    return samples


@torch.no_grad()
def measure(
    samples: list[tuple[Row, Any, Any, Any]], policy: DiagnosticsConfig
) -> None:
    """Reduce matched changes and transfer only scalars, leaving zero ratios undefined."""
    pending: list[tuple[Row, str, Any]] = []
    for row, p, indices, before in samples:
        delta = torch.linalg.vector_norm(torch.take(p, indices).float() - before)
        if "update_rms" in policy.enabled:
            pending.append((row, "update_rms", delta / before.numel() ** 0.5))
        if "relative_change" in policy.enabled:
            norm = torch.linalg.vector_norm(before)
            pending.append(
                (row, "relative_change", torch.where(norm == 0, -1.0, delta / norm))
            )
    if pending:
        values = torch.stack([v for _, _, v in pending]).cpu().tolist()
        for (row, k, _), v in zip(pending, values, strict=True):
            if not math.isfinite(v):
                raise ValueError("Nonfinite update sample")
            if v >= 0:
                row[k] = v
            elif v == -1:
                row["zero_denominator"] = True
