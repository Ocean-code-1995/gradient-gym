"""HF Jobs SDK boundary. Never serialize credentials or raw job responses."""

import os
import re
import time
from typing import Any, Literal

from huggingface_hub import HfApi, get_token
from pydantic import BaseModel, ConfigDict

from gradient_gym.artifacts.storage import Row


class Offer(BaseModel):
    """One machine, normalized to USD/hour and per-device memory."""

    model_config = ConfigDict(strict=True, allow_inf_nan=False)
    provider: Literal["huggingface"] = "huggingface"
    scope: str = "global"
    tier: str = "on-demand"
    currency: str = "USD"
    increment_seconds: int = 60
    sku: str
    gpu: str
    count: int
    vram: float | None
    cpu: str
    ram: str
    storage: str
    hourly: float | None
    unit: str
    stock: str
    raw_stock: str | None
    observed: int
    expires: int


def normalize(machine: Any, now: int) -> Offer:
    """The provider reports total VRAM and a rate per billing unit."""
    gpu = machine.accelerator
    count = int(gpu.quantity)
    match = re.fullmatch(r"([0-9.]+)\s*G(?:i)?B", gpu.vram or "", re.I)
    rate = machine.unit_cost_usd
    factor = {"minute": 60, "hour": 1, "second": 3600}.get(machine.unit_label)
    stock = machine.availability
    return Offer(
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


def client() -> HfApi:
    """Use the personal login only on the coordinator."""
    return HfApi(endpoint="https://huggingface.co")


def catalog(api: Any) -> Row:
    """Allow discovery even when the user lacks billing access."""
    now = int(time.time())
    offers = [
        normalize(m, now).model_dump()
        for m in api.list_jobs_hardware()
        if m.accelerator and m.accelerator.manufacturer.lower() == "nvidia"
    ]
    account = credits = None
    try:
        account = api.whoami()["name"]
        credits = api.get_credits(namespace=account).balance_usd
    except Exception:
        pass
    return {"account": account, "credits": credits, "offers": offers, "observed": now}


def writer_token() -> str:
    """Never reuse the coordinator token on a worker."""
    secret = os.getenv("GG_HF_MODEL_TOKEN")
    if not secret or secret == get_token():
        raise ValueError(
            "Set GG_HF_MODEL_TOKEN to a distinct fine-grained private model write token"
        )
    return secret


def private_model(api: Any, repo: str, revision: str | None = None) -> Any:
    """Require the exact, private Hub destination."""
    info = api.model_info(repo, revision=revision, files_metadata=True)
    if (
        info.private is not True
        or info.id != repo
        or (revision and info.sha != revision)
    ):
        raise ValueError(
            "Expected an accessible private repository at the reviewed revision"
        )
    return info
