"""Stable coordinate sampling, independent of the training RNG."""

from hashlib import sha256
from random import Random
from typing import Any

import torch

from gradient_gym.artifacts.storage import Row
from gradient_gym.config.models.diagnostics import DiagnosticsConfig

POSITIVE = tuple(2.0**i for i in range(-23, -7))
EDGES = tuple(-x for x in reversed(POSITIVE)) + (0.0,) + POSITIVE


def coordinates(name: str, p: Any, policy: DiagnosticsConfig) -> Any:
    """Draw unique flat positions without allocating a full permutation."""
    if p.numel() <= policy.sample_size:
        return torch.arange(p.numel(), device=p.device)
    identity = f"v1:{policy.sample_seed}:{name}:{tuple(p.shape)}"
    rng = Random(sha256(identity.encode()).digest())
    return torch.tensor(
        rng.sample(range(p.numel()), policy.sample_size), device=p.device
    )


def distribution(x: Any, enabled: tuple[str, ...]) -> Row:
    """Use half-open signed bins plus tails, linear quantiles and separate zero mass."""
    result: Row = {}
    if "histogram" in enabled:
        edges = x.new_tensor(EDGES)
        ids = torch.bucketize(x, edges, right=True)
        # Fixed output shape; do not synchronize each tensor to size a bincount.
        counts = x.new_zeros(len(EDGES) + 1)
        counts.scatter_add_(0, ids, ((x != 0) & torch.isfinite(x)).float())
        result["histogram"] = torch.cat([counts, (x == 0).sum().float().reshape(1)])
    if "percentiles" in enabled:
        q = torch.quantile(x, x.new_tensor([0.05, 0.5, 0.95]))
        result["percentiles"] = torch.cat([q, torch.quantile(x.abs(), 0.99).reshape(1)])
    return result
