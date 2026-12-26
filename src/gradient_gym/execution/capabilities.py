"""Device identification."""

import platform
import subprocess
from typing import Any


def describe(device: Any, torch: Any) -> str:
    """Return a readable device description."""
    if device.type == "cuda":
        return torch.cuda.get_device_name(device)
    if device.type == "mps":
        try:
            return subprocess.check_output(
                ["/usr/sbin/sysctl", "-n", "machdep.cpu.brand_string"],
                text=True,
                stderr=subprocess.DEVNULL,
            ).strip()
        except (OSError, subprocess.CalledProcessError):
            return "Apple GPU (chip name unavailable)"
    return platform.machine()
