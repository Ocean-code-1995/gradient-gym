"""Bind selective training to the reviewed model before optimizer creation."""

from typing import Any

from gradient_gym.artifacts.storage import Row


def freeze(model: Any, selection: Row) -> None:
    """Apply an exact mask to unique tensors, rejecting changed aliases or shapes."""
    if selection["strategy"] == "full":
        return
    named = dict(model.named_parameters())
    names = selection["names"]
    if (
        not names
        or not set(names) <= named.keys()
        or sum(p.numel() for p in named.values()) != selection["total"]
    ):
        raise ValueError("Model inventory differs from selection")
    if (
        any(list(named[n].shape) != selection["shapes"][n] for n in names)
        or sum(named[n].numel() for n in names) != selection["trainable"]
    ):
        raise ValueError("Selected shapes or parameter counts changed")
    for n, p in named.items():
        p.requires_grad_(n in names)


def verify_optimizer(model: Any, optimizer: Any) -> None:
    """Require exact membership, including no repeated tied tensor."""
    actual = [id(p) for g in optimizer.param_groups for p in g["params"]]
    if sorted(actual) != sorted(id(p) for p in model.parameters() if p.requires_grad):
        raise ValueError("Optimizer differs from reviewed mask")


_MAX_SAMPLES = 512


def sample_indices(size: int) -> list[int]:
    """Space at most 512 indices across a flattened tensor, including both ends.

    Python integer arithmetic avoids CUDA linspace rounding the last index
    up to the tensor size when the endpoint exceeds float32 precision.
    """
    if size < 0:
        raise ValueError("Tensor size cannot be negative")
    if size <= _MAX_SAMPLES:
        return list(range(size))
    return [i * (size - 1) // (_MAX_SAMPLES - 1) for i in range(_MAX_SAMPLES)]


def probes(model: Any) -> dict[str, Any]:
    """Capture bounded samples during the preflight backward pass."""
    import torch

    snapshots = {}
    for n, p in model.named_parameters():
        if not p.requires_grad and p.grad is not None:
            raise ValueError("Frozen tensor has a gradient")
        if p.requires_grad and p.grad is None:
            raise ValueError("Disconnected selected parameter: " + n)
        indices = torch.tensor(
            sample_indices(p.numel()), device=p.device, dtype=torch.long
        )
        snapshots[n] = (indices, p.detach().flatten()[indices])
    if not any(
        p.grad is not None and torch.count_nonzero(p.grad).item()
        for p in model.parameters()
    ):
        raise ValueError("No active gradient")
    return snapshots


def verify_updates(model: Any, before: dict[str, Any]) -> Row:
    """Check sampled frozen values and require a finite selected change."""
    import torch

    changed = []
    for n, p in model.named_parameters():
        indices, old = before[n]
        now = p.detach().flatten()[indices]
        if not torch.isfinite(now).all():
            raise ValueError("Nonfinite weight sample")
        if not torch.equal(old, now):
            if not p.requires_grad:
                raise ValueError("Frozen weight changed: " + n)
            changed.append(n)
    if not changed:
        raise ValueError("No finite weight update verified")
    return {
        "changed_samples": changed,
        "probe": "evenly spaced, up to 512 per tensor",
        "frozen_checked": True,
    }
