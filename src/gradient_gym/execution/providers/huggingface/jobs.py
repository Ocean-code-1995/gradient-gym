"""Map Jobs labels, execution options and status to the coordinator contract."""

import time
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from huggingface_hub import Volume

from gradient_gym.artifacts.storage import Row

from ...deployment import BOOTSTRAP
from ...resources import GPU, Memory, ResourceSample
from ..contracts import JobRef, Status
from .hub import writer_token


def _reference(job: Any) -> JobRef:
    owner = getattr(getattr(job, "owner", None), "name", None)
    key = (job.labels or {}).get("gradient-gym")
    if not (
        isinstance(owner, str)
        and owner
        and isinstance(key, str)
        and key
        and isinstance(job.id, str)
        and job.id
    ):
        raise ValueError("Provider identity mismatch")
    return JobRef(owner, key, job.id)


@dataclass
class Jobs:
    """Translate approved plans into single-attempt Jobs calls and labeled references."""

    api: Any

    def account(self) -> str:
        """Read the authenticated namespace from the current Hub session."""
        return self.api.whoami()["name"]

    def find(self, account: str, key: str) -> list[JobRef]:
        """Match the request label inside the reviewed account namespace."""
        return [
            _reference(j)
            for j in self.api.list_jobs(namespace=account, labels={"gradient-gym": key})
            if (j.labels or {}).get("gradient-gym") == key
        ]

    def status(self, account: str, job_id: str) -> Status:
        """Reject unknown stages and report elapsed seconds only after startup."""
        job = self.api.inspect_job(namespace=account, job_id=job_id)
        state = job.status.stage
        if state not in {
            "SCHEDULING",
            "RUNNING",
            "CANCELED",
            "COMPLETED",
            "DELETED",
            "ERROR",
        }:
            raise ValueError("Unknown provider stage; inspect Jobs manually")
        elapsed = None
        if getattr(job, "started_at", None):
            end = job.finished_at.timestamp() if job.finished_at else time.time()
            elapsed = max(0, int(end - job.started_at.timestamp()))

        def timestamp(field: str) -> int | None:
            value = getattr(job, field, None)
            return int(value.timestamp()) if value else None

        message = str(getattr(job.status, "message", "")).lower()
        return Status(
            _reference(job),
            state,
            elapsed,
            submitted_at=timestamp("created_at"),
            started_at=timestamp("started_at"),
            finished_at=timestamp("finished_at"),
            hardware_pending=state == "SCHEDULING"
            and "waiting for requested hardware"
            in message.replace("the requested", "requested"),
        )

    def cancel(self, ref: JobRef) -> None:
        """Ask Jobs to cancel; subsequent polling confirms the outcome."""
        self.api.cancel_job(namespace=ref.account, job_id=ref.job_id)

    def sample(self, ref: JobRef) -> ResourceSample | None:
        """Normalize one live reading, dropping unrelated provider metadata."""
        rows = self.api.fetch_job_metrics(
            namespace=ref.account, job_id=ref.job_id, follow=False
        )
        row = next(iter(rows), None)
        if row is None:
            return None
        return ResourceSample(
            at=time.time(),
            replica=row.get("replica", "default"),
            cpu=row["cpu_usage_pct"],
            ram=Memory(used=row["memory_used_bytes"], total=row["memory_total_bytes"]),
            gpus=[
                GPU(
                    device=name,
                    utilization=g["utilization"],
                    used=g["memory_used_bytes"],
                    total=g["memory_total_bytes"],
                )
                for name, g in row.get("gpus", {}).items()
            ],
        )

    def logs(self, ref: JobRef) -> Iterable[str]:
        """Fetch a snapshot without following the remote stream."""
        return self.api.fetch_job_logs(
            namespace=ref.account, job_id=ref.job_id, follow=False
        )

    def submit(self, plan: Row) -> str:
        """Mount private inputs read-only. Never forward a Jobs token."""
        volumes = [
            Volume(
                type="bucket",
                source=plan["bucket"],
                path=part,
                mount_path="/" + part,
                read_only=part == "input",
            )
            for part in ("input", "output")
        ]
        if plan["stage"] == "evaluation":
            volumes.append(
                Volume(
                    type="model",
                    source=plan["repo"],
                    revision=plan["revision"],
                    mount_path="/models/sft",
                    read_only=True,
                )
            )
            d = plan.get("design")
            if not d or not d["reuse"]:
                reference = d["reference"] if d else plan["recipe"]["model"]
                volumes.append(
                    Volume(
                        type="model",
                        source=reference["repository"] if d else reference["name"],
                        revision=reference["revision"],
                        mount_path="/models/base",
                        read_only=True,
                    )
                )
        return str(
            self.api.run_job(
                namespace=plan["account"],
                image=plan["image"],
                command=["python", "-c", BOOTSTRAP, plan["sha256"]],
                volumes=volumes,
                flavor=plan["sku"],
                timeout=plan["minutes"] * 60,
                attempts=1,
                labels={"gradient-gym": plan["key"]},
                secrets={"GG_UPLOAD": writer_token()}
                if plan["stage"] == "training"
                else None,
            ).id
        )
