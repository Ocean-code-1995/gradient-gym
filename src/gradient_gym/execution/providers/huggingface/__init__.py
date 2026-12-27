"""Hugging Face composition root; constructing adapters makes no requests."""

from typing import Any

from huggingface_hub import HfApi

from ..contracts import Services
from .catalog import Hardware
from .hub import Hub
from .jobs import Jobs
from .storage import Buckets


def client(sdk: Any = None) -> Services:
    """Use the personal login only on the coordinator."""
    api = HfApi(endpoint="https://huggingface.co") if sdk is None else sdk
    return Services("huggingface", Hardware(api), Jobs(api), Buckets(api), Hub(api))
