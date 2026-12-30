"""Normalized read-only offers and explicit capabilities for paid execution."""

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field

from gradient_gym.artifacts.storage import Row
from gradient_gym.execution.resources import ResourceSample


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
    """Expose time-limited offers independently of paid job controls."""

    def catalog(self) -> Catalog:
        """Fetch offers and any available account credit without reserving hardware."""
        ...


@dataclass(frozen=True)
class JobRef:
    """Bind the provider job ID to the original account and local request key."""

    account: str
    key: str
    job_id: str


@dataclass(frozen=True)
class Status:
    """Normalized provider stage and elapsed wall time in seconds."""

    reference: JobRef
    state: Literal["RUNNING", "SCHEDULING", "ERROR", "COMPLETED", "CANCELED", "DELETED"]
    elapsed_seconds: int | None = None
    submitted_at: int | None = None
    started_at: int | None = None
    finished_at: int | None = None
    hardware_pending: bool = False


class ResourceCollector(Protocol):
    """Supply optional point-in-time metrics, never job lifecycle decisions."""

    def sample(self, ref: JobRef) -> ResourceSample | None:
        """Read one current provider sample without historical replay."""
        ...


class JobControl(Protocol):
    """Control one provider attempt after the coordinator checks authorization.

    The coordinator owns approval and reconciliation. A failed response to
    submit does not prove that the provider rejected the request.
    """

    def account(self) -> str:
        """Identify the active account for comparison with the reviewed owner."""
        ...

    def find(self, account: str, key: str) -> list[JobRef]:
        """Return matches for reconciliation without choosing among ambiguous jobs."""
        ...

    def submit(self, plan: Row) -> str:
        """Dispatch an approved stage once and return its provider job ID."""
        ...

    def status(self, account: str, job_id: str) -> Status:
        """Read normalized state and elapsed time when available."""
        ...

    def cancel(self, ref: JobRef) -> None:
        """Request cancellation without assuming the machine has been released."""
        ...

    def logs(self, ref: JobRef) -> Iterable[str]:
        """Read available provider output for live observation import."""
        ...


class Transfers(Protocol):
    """Exchange worker inputs and durable outputs independently of model storage."""

    def destination(self, account: str, key: str) -> str:
        """Name the staging location for an account and request without creating it."""
        ...

    def stage(self, plan: Row, data: bytes) -> None:
        """Upload reviewed bundle bytes to private attempt storage."""
        ...

    def cleanup(self, bucket: str, owner: str) -> str:
        """Remove only owned staging data or return a manual inspection outcome."""
        ...

    def receipt(self, bucket: str, folder: Path) -> None:
        """Fetch the worker result and completion digest for local verification."""
        ...

    def journal(self, bucket: str, folder: Path) -> list[Path]:
        """Fetch flushed event files for ordered backfill after a monitoring gap."""
        ...


@dataclass(frozen=True)
class ModelFile:
    """Describe file size in bytes and the provider checksum when available."""

    size: int
    sha256: str | None


class Repository(Protocol):
    """Pin model and dataset inputs separately from job and staging lifecycles."""

    def revision(self, name: str, revision: str, *, dataset: bool = False) -> str:
        """Resolve the selected dataset or model reference to a commit."""
        ...

    def output_revision(self, repo: str) -> str:
        """Check the training destination and return its starting revision."""
        ...

    def files(self, repo: str, revision: str) -> dict[str, ModelFile]:
        """List file metadata for the requested checkpoint revision."""
        ...

    def download(self, repo: str, name: str, revision: str, folder: Path) -> Path:
        """Materialize one pinned file and return its local path."""
        ...


@dataclass(frozen=True)
class Services:
    """Only fully configured providers can be selected for paid requests."""

    provider: str
    discovery: Discovery
    jobs: JobControl
    transfers: Transfers
    repository: Repository
    collector: ResourceCollector | None = None
