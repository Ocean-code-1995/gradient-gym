"""Reduce gradients without retaining parameters or changing optimizer state."""

from typing import Any

import torch

from gradient_gym.artifacts.storage import Row
from gradient_gym.config.models.diagnostics import DiagnosticsConfig


def reduce_gradient(g: Any, keys: tuple[str, ...]) -> Row:
    """Share one higher precision norm across requested measurements."""
    values: Row = {}
    if "rms" in keys or "contribution" in keys:
        norm = torch.linalg.vector_norm(
            g, dtype=torch.float64 if g.dtype == torch.float64 else torch.float32
        )
        if "rms" in keys:
            values["rms"] = norm / g.numel() ** 0.5
        if "contribution" in keys:
            values["contribution"] = norm.square()
    if "maximum" in keys:
        low, high = torch.aminmax(g)
        values["maximum"] = torch.maximum(-low, high).float()
    if "zeros" in keys:
        values["zeros"] = 1 - torch.count_nonzero(g) / g.numel()
    return values


@torch.no_grad()
def capture(model: Any, policy: DiagnosticsConfig) -> list[Row]:
    """Copy only compact scalar summaries to the host in one batch."""
    rows: list[Row] = []
    pending: list[tuple[Row, str, Any]] = []
    for name, p in model.named_parameters():
        row: Row = {"name": name, "shape": list(p.shape), "status": "measured"}
        rows.append(row)
        if not p.requires_grad:
            row["status"] = "frozen"
        elif policy.scope and not set(name.split(".")).intersection(policy.scope):
            row["status"] = "excluded"
        elif p.grad is None:
            row["status"] = "missing"
        elif p.grad.layout != torch.strided or not p.numel():
            row["status"] = "unsupported"
        else:
            values = reduce_gradient(p.grad.detach(), policy.enabled)
            pending.extend((row, k, v) for k, v in values.items())
    if pending:
        numbers = torch.stack([v for _, _, v in pending]).cpu().tolist()
        for (row, key, _), value in zip(pending, numbers, strict=True):
            row[key] = value
    return rows
