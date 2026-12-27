"""Normalized read-only offers and explicit capabilities for paid execution."""

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field

from gradient_gym.artifacts.storage import Row


class Offer(BaseModel):
    """One machine, normalized to USD/hour and per-device memory."""

    model_config = ConfigDict(strict=True, allow_inf_nan=False)
    provider: str
    scope: str = "global"
    tier: str = "on-demand"
    currency: str = "USD"
    increment_seconds: int = Field(gt=0)
    sku: str
    gpu: str
    count: int
    vram: float | None
    cpu: str
    ram: str
    storage: str
    hourly: float | None = Field(gt=0)
    unit: str
    stock: str
    raw_stock: str | None
    observed: int
    expires: int


class Catalog(BaseModel):
    """Account and available USD credit may be absent for discovery."""

    model_config = ConfigDict(strict=True, allow_inf_nan=False)
    account: str | None
    credits: float | None
    offers: list[Offer]
    observed: int


class Discovery(Protocol):
    def catalog(self) -> Catalog: ...


@dataclass(frozen=True)
class JobRef:
    account: str
    key: str
    job_id: str


@dataclass(frozen=True)
class Status:
    """Normalized provider stage and elapsed wall time in seconds."""

    reference: JobRef
    state: Literal["RUNNING", "SCHEDULING", "ERROR", "COMPLETED", "CANCELED", "DELETED"]
    elapsed_seconds: int | None = None


class JobControl(Protocol):
    def account(self) -> str: ...
    def find(self, account: str, key: str) -> list[JobRef]: ...
    def submit(self, plan: Row) -> str: ...
    def status(self, account: str, job_id: str) -> Status: ...
    def cancel(self, ref: JobRef) -> None: ...
    def logs(self, ref: JobRef) -> Iterable[str]: ...


class Transfers(Protocol):
    def destination(self, account: str, key: str) -> str: ...
    def stage(self, plan: Row, data: bytes) -> None: ...
    def cleanup(self, bucket: str, owner: str) -> str: ...
    def receipt(self, bucket: str, folder: Path) -> None: ...
    def journal(self, bucket: str, folder: Path) -> list[Path]: ...


@dataclass(frozen=True)
class ModelFile:
    size: int
    sha256: str | None


class Repository(Protocol):
    def revision(self, name: str, revision: str, *, dataset: bool = False) -> str: ...
    def output_revision(self, repo: str) -> str: ...
    def files(self, repo: str, revision: str) -> dict[str, ModelFile]: ...
    def download(self, repo: str, name: str, revision: str, folder: Path) -> Path: ...


@dataclass(frozen=True)
class Services:
    """Only fully configured providers can be selected for paid requests."""

    provider: str
    discovery: Discovery
    jobs: JobControl
    transfers: Transfers
    repository: Repository
