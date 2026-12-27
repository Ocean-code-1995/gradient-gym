"""Explicit worker placement policy."""

import os
from typing import Any

from gradient_gym.config.models.execution import Execution


def select_device(config: Execution, torch: Any) -> Any:
    """Resolve the worker device without silent CPU fallback.

    Local auto selection tries CUDA then MPS. CPU diagnostics require an
    explicit CPU request and require_gpu disabled. Real model loading has
    a separate accelerator requirement.

    Raises:
        RuntimeError: If no requested device is available or MPS permits
            implicit CPU fallback.
    """
    candidates = ["cuda", "mps"] if config.provider == "local" else ["cuda"]
    if config.device != "auto":
        candidates = [config.device]
    for name in candidates:
        if name == "cuda" and torch.cuda.is_available():
            return torch.device("cuda", torch.cuda.current_device())
        if name == "mps" and torch.backends.mps.is_available():
            if os.getenv("PYTORCH_ENABLE_MPS_FALLBACK", "0") != "0":
                raise RuntimeError("Unset PYTORCH_ENABLE_MPS_FALLBACK and restart.")
            return torch.device("mps", 0)
        if name == "cpu" and not config.require_gpu:
            return torch.device("cpu")
    raise RuntimeError(
        f"Requested GPU ({config.device}) unavailable. Check PyTorch or the worker. "
        "CPU debugging requires device: cpu and require_gpu: false."
    )
