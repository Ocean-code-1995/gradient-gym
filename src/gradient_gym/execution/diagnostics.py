"""Verify placement and a tiny forward/backward pass."""

import platform
from typing import Any

from .capabilities import describe
from .devices import Execution, select_device


def check_placement(model: Any, device: Any) -> None:
    """Call after model preparation, before the first training batch."""
    seen = False
    for name, tensor in (*model.named_parameters(), *model.named_buffers()):
        seen = True
        if tensor.device != device:
            raise RuntimeError(f"{name} on {tensor.device}, expected {device}")
    if not seen:
        raise RuntimeError("Cannot verify placement of an empty model")


def probe(config: Execution) -> dict[str, str]:
    """Test local placement and a tiny forward and backward pass.

    Remote configuration returns a plan-only message without contacting the
    provider. Neither outcome estimates full training memory requirements.
    """
    if config.provider == "huggingface":
        return {"Plan only": "Worker hardware unverified. No job submitted."}
    import torch

    device = select_device(config, torch)

    model = torch.nn.Linear(4, 2).to(device)
    check_placement(model, device)
    loss = model(torch.ones(2, 4, device=device)).square().mean()
    loss.backward()
    if loss.device != device or not torch.isfinite(loss).item():
        raise RuntimeError("Invalid loss or unexpected loss device")
    for param in model.parameters():
        grad = param.grad
        if (
            grad is None
            or grad.device != device
            or not torch.isfinite(grad).all().item()
        ):
            raise RuntimeError("Missing, misplaced or nonfinite gradient")

    return {
        "Worker platform": platform.platform(),
        "Selected device": f"{device} · {describe(device, torch)}",
        "PyTorch": str(torch.__version__),
        "Verified placement": str(device),
        "Probe passed": "Tiny FP32 forward and backward only",
    }
