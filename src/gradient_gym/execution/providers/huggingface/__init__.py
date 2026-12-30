"""Hugging Face composition root; constructing adapters makes no requests."""

from typing import Any

from huggingface_hub import HfApi

from ..contracts import Services
from .catalog import Hardware
from .hub import Hub, coordinator_token, credential_status
from .jobs import Jobs
from .storage import Buckets


def readiness(check: bool) -> dict[str, Any]:
    """Inspect credentials without allowing implicit SDK login."""
    return credential_status(
        HfApi(endpoint="https://huggingface.co", token=False), check
    )


def client(sdk: Any = None) -> Services:
    """Use the personal login only on the coordinator."""
    api = (
        HfApi(endpoint="https://huggingface.co", token=coordinator_token() or False)
        if sdk is None
        else sdk
    )
    jobs = Jobs(api)
    return Services(
        "huggingface",
        Hardware(api),
        jobs,
        Buckets(api),
        Hub(api),
        jobs if hasattr(api, "fetch_job_metrics") else None,
    )
