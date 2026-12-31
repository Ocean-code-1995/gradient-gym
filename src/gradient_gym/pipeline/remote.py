"""Single-attempt coordinator. Reconciliation never launches work."""

import fcntl
import json
import re
import time
from pathlib import Path

from gradient_gym.artifacts import ExperimentWriter
from gradient_gym.artifacts.layout import component
from gradient_gym.artifacts.manifest import load_manifest
from gradient_gym.artifacts.storage import Row, emit, events, read, save
from gradient_gym.execution.contracts import ReceiptError
from gradient_gym.execution.providers.contracts import JobRef, Services, Status

from .course_progress import parse_progress, record_progress
from .job_diagnostics import DiagnosticTail
from .remote_results import ReceiptPending, complete, ingest
from .remote_submission import fail_staging
from .remote_submission import submit_remote as submit_remote
from .telemetry import monitor

RECEIPT_GRACE_SECONDS = 300


def reconcile(api: Services, plan: Row) -> Status:
    """Inspect a known ID or a unique owned match. Never dispatch on refresh."""
    account, key = plan["account"], plan["key"]
    job_id = plan["job_id"]
    if job_id is None:
        jobs = api.jobs.find(account, key)
        if (
            len(jobs) != 1
            or jobs[0].account != account
            or jobs[0].key != key
            or not jobs[0].job_id
        ):
            raise ValueError(
                "Uncertain submission. Inspect Jobs manually; no automatic retry."
            )
        job_id = jobs[0].job_id
    job = api.jobs.status(account, job_id)
    if job.reference != JobRef(account, key, job_id):
        raise ValueError("Provider identity mismatch")
    plan["job_id"] = job_id
    return job


def _read_attempt(api: Services, remote: Path, key: str) -> Row:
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
        or not isinstance(plan.get("recipe"), dict)
        or not isinstance(plan["recipe"].get("execution"), dict)
        or plan["recipe"]["execution"].get("provider") != api.provider
        or not isinstance(plan.get("account"), str)
        or plan.get("bucket") != api.transfers.destination(plan["account"], key)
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


def archived_diagnostics(api: Services, path: Path) -> Row:
    """Read one finished training attempt after validating owner and provider labels."""
    record = load_manifest(path)
    plan = _read_attempt(api, component(path, "remote.json"), record.run_id)
    if (
        record.status not in {"failed", "cancelled", "succeeded"}
        or plan["stage"] != "training"
        or not plan["job_id"]
        or api.jobs.account() != plan["account"]
    ):
        raise ValueError("Finished training job required")
    tail = DiagnosticTail()
    try:
        ref = reconcile(api, plan).reference
        for line in api.jobs.logs(ref):
            tail.observe(line, ref.key)
    except Exception:
        tail.unavailable = True
    return tail.snapshot()


def sync(
    api: Services,
    path: Path,
    cancel: bool = False,
    *,
    diagnostics: DiagnosticTail | None = None,
) -> Row:
    """Reconcile one registered attempt under the dispatch lock.

    May import progress, retry receipt publication, clean up owned staging
    or request cancellation. Never submit another job. An unresolved provider
    state is not evidence that it is safe to retry dispatch.
    """
    with component(path, ".live/monitor.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        record = load_manifest(path)
        remote = component(path, "remote.json")
        plan = _read_attempt(api, remote, record.run_id)
        if record.status != "running":
            return plan
        if plan.get("scoring"):
            if cancel:
                (path / "cancel").touch()
            return plan
        writer = ExperimentWriter.attach(path)
        writer.clock = 0
        rows = events(path, internal=True)
        if rows and rows[-1].get("status") in {"failed", "cancelled", "succeeded"}:
            writer.finish(rows[-1]["status"])
            return plan
        if api.jobs.account() != plan["account"]:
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
        _poll(api, writer, plan, diagnostics)

    return plan


def _poll(
    api: Services,
    writer: ExperimentWriter,
    plan: Row,
    diagnostics: DiagnosticTail | None,
) -> None:
    path = writer.path
    remote = path / "remote.json"
    job = reconcile(api, plan)
    state = job.state
    plan.pop("reason", None)
    if job.hardware_pending:
        plan["reason"] = "hardware_pending"
    for field in ("submitted_at", "started_at", "finished_at"):
        value = getattr(job, field)
        if value is not None:
            plan[field] = value
    if job.elapsed_seconds is not None:
        plan["elapsed_seconds"] = job.elapsed_seconds
    terminal = state in {"COMPLETED", "CANCELED", "DELETED", "ERROR"}
    if plan["released"] and not terminal:
        raise ValueError("Provider terminal status changed; inspect Jobs manually")
    plan.update(state=state, observed=int(time.time()), released=terminal)
    if terminal:
        plan.setdefault("resource_end", time.time())
        plan["cancel_pending"] = False
    save(remote, plan)
    if state == "RUNNING" and not plan["cancel_pending"]:
        monitor(path, job.reference, api.collector)
    if plan["cancel_pending"] and not plan.get("cancel_sent"):
        api.jobs.cancel(job.reference)
        plan["cancel_sent"] = True
        save(remote, plan)
    plan["events_degraded"] = True
    try:
        _sync_events(api, path, plan, job.reference, terminal, diagnostics)
    finally:
        save(remote, plan)
    if state == "RUNNING" or terminal:
        from .optimization import recover

        try:
            recover(writer, plan, api.transfers)
        except Exception:
            plan["optimization_unavailable"] = True
    if state == "RUNNING" or terminal:
        kind = "provider_released" if terminal else "provider_running"
        if not any(
            e.get("kind") == kind and e["stage"] == "deployment" for e in events(path)
        ):
            emit(
                path,
                "deployment",
                kind=kind,
                category="artifacts" if terminal else "setup",
                severity="info",
            )
    if terminal:
        _finish(api, writer, plan)


def _sync_events(
    api: Services,
    path: Path,
    plan: Row,
    ref: JobRef,
    terminal: bool,
    diagnostics: DiagnosticTail | None,
) -> None:
    state = plan["state"]
    lines = []
    progress = []
    log_error = False
    try:
        for line in api.jobs.logs(ref):
            if diagnostics is not None:
                diagnostics.observe(line, ref.key)
            if plan["stage"] == "evaluation":
                if plan.get("design"):
                    match = re.fullmatch(
                        r"GG_BENCH (base|sft) ([0-9]{1,4}) ([0-9]{1,4})", line.strip()
                    )
                    if match:
                        arm = match[1]
                        step, total = int(match[2]), int(match[3])
                        d = plan["design"]
                        p = d["protocol"]
                        observed = plan.setdefault("generated", {})
                        if (
                            total == len(p["ids"]) * p["attempts"]
                            and observed.get(arm, -1) < step <= total
                            and not (arm == "base" and d["reuse"])
                        ):
                            emit(
                                path,
                                arm,
                                step=step,
                                total=total,
                                event_id=f"generation-{arm}-{step}",
                            )
                            observed[arm] = step
                    continue
                if point := parse_progress(line):
                    progress.append(point)
                continue
            if line.strip() == "GG_SETUP ready":
                plan["environment"] = "ready"
            elif line.strip() == "GG_SETUP started":
                plan.setdefault("environment", "started")
            if "GG_EVENT " in line:
                try:
                    lines.append(json.loads(line.split("GG_EVENT ", 1)[1]))
                except ValueError:
                    continue
    except Exception:
        log_error = True
        if diagnostics is not None:
            diagnostics.unavailable = True
    record_progress(path, plan, progress)
    contiguous = ingest(path, lines)
    if not log_error and contiguous:
        plan["events_synced_at"] = int(time.time())
        plan["events_degraded"] = False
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


_WORKER_OPERATIONS = frozenset(
    {
        "dataset_loading",
        "dataset_split",
        "tokenization",
        "tokenizer_loading",
        "weight_loading",
        "selection_application",
        "trainer_initialization",
        "gradient_preflight",
        "weight_sampling",
        "optimizer_verification",
        "optimization",
        "update_verification",
        "serialization",
        "adapter_save",
        "adapter_reload",
        "adapter_merge",
        "checkpoint_upload",
        "checkpoint_reload",
    }
)


def _failure_message(path: Path, state: str) -> str:
    """Show the innermost failed worker operation without exposing provider logs."""
    for event in events(path):
        kind = event.get("kind", "")
        if (
            event.get("attempt") == event.get("run_id")
            and event.get("severity") == "error"
            and isinstance(kind, str)
            and kind.endswith("_failed")
            and kind.removesuffix("_failed") in _WORKER_OPERATIONS
        ):
            operation = kind.removesuffix("_failed").replace("_", " ")
            return f"HF job {state} during {operation}; inspect provider logs"
    return f"HF job {state}; inspect provider logs"


def _finish(api: Services, writer: ExperimentWriter, plan: Row) -> None:
    path = writer.path
    remote = path / "remote.json"
    state = plan["state"]
    if state == "COMPLETED":
        try:
            complete(api, path, plan)
            if plan.get("scoring"):
                return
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
        writer.finish("failed", error=_failure_message(path, state))
