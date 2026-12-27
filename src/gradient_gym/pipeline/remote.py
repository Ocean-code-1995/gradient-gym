"""Single-attempt coordinator. Reconciliation never launches work."""

import fcntl
import json
import time
from pathlib import Path
from typing import Any

from huggingface_hub.errors import EntryNotFoundError

from gradient_gym.artifacts import ExperimentWriter
from gradient_gym.artifacts.layout import component
from gradient_gym.artifacts.manifest import load_manifest
from gradient_gym.artifacts.storage import Row, events, read, save
from gradient_gym.execution.contracts import ReceiptError

from .remote_results import ReceiptPending, complete, ingest
from .remote_submission import fail_staging
from .remote_submission import submit_remote as submit_remote

RECEIPT_GRACE_SECONDS = 300


def _matches(job: Any, plan: Row) -> bool:
    """Require both the attempt label and provider-reported account."""
    return (
        getattr(getattr(job, "owner", None), "name", None) == plan["account"]
        and (job.labels or {}).get("gradient-gym") == plan["key"]
        and isinstance(job.id, str)
        and bool(job.id)
    )


def reconcile(api: Any, plan: Row) -> Any:
    """Inspect a known ID or a unique owned match. Never dispatch on refresh."""
    account = plan["account"]
    job_id = plan["job_id"]
    if job_id is None:
        jobs = [
            job
            for job in api.list_jobs(
                namespace=account, labels={"gradient-gym": plan["key"]}
            )
            if (job.labels or {}).get("gradient-gym") == plan["key"]
        ]
        if len(jobs) != 1 or not _matches(jobs[0], plan):
            raise ValueError(
                "Uncertain submission. Inspect Jobs manually; no automatic retry."
            )
        job_id = jobs[0].id
    job = api.inspect_job(namespace=account, job_id=job_id)
    if not _matches(job, plan) or job.id != job_id:
        raise ValueError("Provider identity mismatch")
    plan["job_id"] = job_id
    return job


def _read_attempt(remote: Path, key: str) -> Row:
    """Treat missing or contradictory evidence as unknown, never as safe staging."""
    try:
        plan = read(remote)
    except (OSError, ValueError):
        raise ValueError(
            "Missing or unreadable attempt state; inspect Jobs manually"
        ) from None
    if (
        not isinstance(plan, dict)
        or plan.get("key") != key
        or not isinstance(plan.get("account"), str)
        or plan.get("bucket") != f"{plan['account']}/gg-{key}"
        or not isinstance(plan.get("state"), str)
        or "job_id" not in plan
        or (
            plan["job_id"] is not None
            and (not isinstance(plan["job_id"], str) or not plan["job_id"])
        )
        or type(plan.get("released")) is not bool
        or type(plan.get("cancel_pending")) is not bool
        or type(plan.get("cancel_sent", False)) is not bool
        or (
            "request_identity" in plan
            and type(plan.get("dispatch_attempted")) is not bool
        )
    ):
        raise ValueError("Invalid attempt state; inspect Jobs manually")
    return plan


def sync(api: Any, path: Path, cancel: bool = False) -> Row:
    """Serialize recovery, cancellation and receipt publication with dispatch."""
    with component(path, ".live/monitor.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        record = load_manifest(path)
        remote = component(path, "remote.json")
        plan = _read_attempt(remote, record.run_id)
        if record.status != "running":
            return plan
        writer = ExperimentWriter.attach(path)
        writer.clock = 0
        rows = events(path, internal=True)
        if rows and rows[-1].get("status") in {"failed", "cancelled", "succeeded"}:
            writer.finish(rows[-1]["status"])
            return plan
        if api.whoami()["name"] != plan["account"]:
            raise ValueError("Switch to the original HF account")
        if (
            plan.get("dispatch_attempted") is False
            and plan["state"] in {"staging", "deployment failed"}
            and plan["job_id"] is None
            and not plan["released"]
            and not plan["cancel_pending"]
            and isinstance(plan.get("staging_owner"), str)
            and plan["staging_owner"].startswith("Gradient Gym staging ")
        ):
            fail_staging(api, writer, plan)
            return plan
        # Older attempts recorded uncertainty in the state label, without a marker.
        if plan.get("dispatch_attempted", True) is not True or (
            plan["job_id"] is None and plan["state"] != "submission uncertain"
        ):
            raise ValueError("Unclear dispatch state; inspect Jobs manually")
        if cancel and not plan["released"]:
            plan["cancel_pending"] = True
            save(remote, plan)
        _poll(api, writer, plan)

    return plan


def _poll(api: Any, writer: ExperimentWriter, plan: Row) -> None:
    path = writer.path
    remote = path / "remote.json"
    job = reconcile(api, plan)
    args = {"namespace": plan["account"], "job_id": plan["job_id"]}
    state = job.status.stage
    if getattr(job, "started_at", None):
        end = job.finished_at.timestamp() if job.finished_at else time.time()
        plan["elapsed_seconds"] = max(0, int(end - job.started_at.timestamp()))
    terminal = state in {"COMPLETED", "CANCELED", "DELETED", "ERROR"}
    if plan["released"] and not terminal:
        raise ValueError("Provider terminal status changed; inspect Jobs manually")
    plan.update(state=state, observed=int(time.time()), released=terminal)
    if terminal:
        plan["cancel_pending"] = False
    save(remote, plan)
    if plan["cancel_pending"] and not plan.get("cancel_sent"):
        api.cancel_job(**args)
        plan["cancel_sent"] = True
        save(remote, plan)
    _sync_events(api, path, plan, args, terminal)
    if terminal:
        _finish(api, writer, plan)


def _sync_events(api: Any, path: Path, plan: Row, args: Row, terminal: bool) -> None:
    state = plan["state"]
    lines = []
    log_error = False
    try:
        for line in api.fetch_job_logs(**args, follow=False):
            if "GG_EVENT " in line:
                try:
                    lines.append(json.loads(line.split("GG_EVENT ", 1)[1]))
                except ValueError:
                    continue
    except Exception:
        log_error = True
    contiguous = ingest(path, lines)
    if (terminal and state != "COMPLETED") or log_error or not contiguous:
        from .remote_results import backfill

        try:
            recovered = backfill(api, plan)
        except Exception:
            if log_error and not terminal:
                raise ValueError(
                    "Live logs unavailable; reconnect to backfill"
                ) from None
        else:
            ingest(path, [*lines, *recovered])


def _finish(api: Any, writer: ExperimentWriter, plan: Row) -> None:
    path = writer.path
    remote = path / "remote.json"
    state = plan["state"]
    if state == "COMPLETED":
        try:
            complete(api, path, plan)
        except ReceiptPending:
            # Persist the deadline across CLI/dashboard and process restarts.
            deadline = plan.setdefault(
                "receipt_deadline", plan["observed"] + RECEIPT_GRACE_SECONDS
            )
            if plan["observed"] < deadline:
                plan["state"] = "Synchronizing artifacts"
                save(remote, plan)
                return
            writer.finish(
                "failed",
                error="HF completed but the receipt was still missing after 5 minutes. Inspect the private bucket.",
            )
            return
        except ReceiptError as exc:
            writer.finish("failed", error=str(exc))
            return
        except (
            KeyError,
            TypeError,
            ValueError,
            FileNotFoundError,
            EntryNotFoundError,
        ) as exc:
            writer.finish(
                "failed",
                error="Provider completed but outputs are incomplete or invalid: "
                + type(exc).__name__,
            )
            return
        save(remote, plan)
        if plan["stage"] == "training":
            writer.finish(
                "succeeded",
                remote_checkpoint={
                    "repository": plan["repo"],
                    "revision": plan["revision"],
                },
            )
        else:
            writer.finish("succeeded")
    elif state == "CANCELED":
        writer.finish("cancelled")
    else:
        writer.finish("failed", error="HF job " + state + "; inspect provider logs")
