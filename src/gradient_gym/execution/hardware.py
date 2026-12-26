"""Compatibility exports for the original hardware probe."""

from gradient_gym.config.models.execution import Execution

from .capabilities import describe
from .devices import select_device
from .diagnostics import check_placement, probe

__all__ = ["Execution", "select_device", "describe", "probe", "check_placement"]
