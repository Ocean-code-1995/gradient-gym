"""Convert Jobs GPU inventory to USD per hour and VRAM per device."""

import re
import time
from dataclasses import dataclass
from typing import Any

from ..contracts import Catalog, Offer


def normalize(machine: Any, now: int) -> Offer:
    """Convert a machine rate to USD/hour and aggregate VRAM to per-device memory."""
    gpu = machine.accelerator
    count = int(gpu.quantity)
    match = re.fullmatch(r"([0-9.]+)\s*G(?:i)?B", gpu.vram or "", re.I)
    rate = machine.unit_cost_usd
    factor = {"minute": 60, "hour": 1, "second": 3600}.get(machine.unit_label)
    stock = machine.availability
    return Offer(
        provider="huggingface",
        increment_seconds={"minute": 60, "hour": 3600, "second": 1}.get(
            machine.unit_label, 60
        ),
        sku=machine.name,
        gpu=gpu.model,
        count=count,
        vram=float(match[1]) / count if match and count else None,
        cpu=machine.cpu,
        ram=machine.ram,
        storage=machine.ephemeral_storage,
        hourly=round(rate * factor, 8) if factor and rate and rate > 0 else None,
        unit=machine.unit_label,
        stock=stock if stock in ("available", "low", "not_available") else "unknown",
        raw_stock=stock,
        observed=now,
        expires=now + 300,
    )


@dataclass
class Hardware:
    """Discover HF offers even when account or billing details are unavailable."""

    api: Any

    def catalog(self) -> Catalog:
        """Permit discovery without billing access."""
        now = int(time.time())
        offers = [
            normalize(m, now)
            for m in self.api.list_jobs_hardware()
            if m.accelerator and m.accelerator.manufacturer.lower() == "nvidia"
        ]
        account = credits = None
        try:
            account = self.api.whoami()["name"]
            credits = self.api.get_credits(namespace=account).balance_usd
        except Exception:
            pass
        return Catalog(account=account, credits=credits, offers=offers, observed=now)
