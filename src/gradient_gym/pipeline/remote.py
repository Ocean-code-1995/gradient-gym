"""Single-attempt coordinator. Reconciliation never launches work."""

import fcntl
import json
import time
from pathlib import Path
from typing import Any

from huggingface_hub.errors import EntryNotFoundError

from gradient_gym.artifacts import ExperimentWriter
from gradient_gym.artifacts.layout import component, locate
from gradient_gym.artifacts.manifest import load_manifest
from gradient_gym.artifacts.storage import Row, emit, read, save
from gradient_gym.config.profiles import EffectiveProfile
from gradient_gym.execution.contracts import ReceiptError
from gradient_gym.execution.deployment import dispatch, stage_bundle

from .quotes import Request, review
from .remote_results import ReceiptPending, complete, ingest

RECEIPT_GRACE_SECONDS = 300


def submit_remote(api: Any, root: Path, req: Request, approval: str) -> str:
    """Persist one intent before any side effect. Never resubmit on ambiguity."""
    try:
        path = locate(req.key, root)
    except FileNotFoundError:
        pass
    else:
        if read(path / "remote.json")["approval"] != approval:
            raise ValueError("Request key already used")
        return req.key
    plan, data = review(api, root, req)
    if plan["approval"] != approval or time.time() >= plan["expires"]:
        raise ValueError("Quote or inputs changed. Review again.")
    exp = req.recipe.experiment
    writer = ExperimentWriter(
        exp.name,
        exp.run_name or req.stage,
        root_dir=root,
        key=req.key,
        seed=exp.seed,
        tags=exp.tags,
        parent_run=req.source,
    )
    path = writer.path
    writer.start()
    writer.log_config(plan["recipe"])
    if req.stage == "training":
        effective = EffectiveProfile.model_validate(plan["effective"])
        save(path / "config/overrides.json", effective.overrides(req.stage))
    save(
        path / "request.json",
        {
            "recipe": plan["recipe"],
            "profile": req.profile,
            **({"effective": plan["effective"]} if req.stage == "training" else {}),
            "action": req.stage,
            "source": req.source,
        },
    )
    plan.pop("credits")
    plan.update(state="staging", job_id=None, cancel_pending=False, released=False)
    save(path / "remote.json", plan)
    emit(path, "deployment", status="queued")
    with component(path, ".live/monitor.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            stage_bundle(api, plan, data)
            if time.time() >= plan["expires"]:
                raise ValueError("Review expired during staging")
        except Exception:
            plan["state"] = "deployment failed"
            save(path / "remote.json", plan)
            writer.finish(
                "failed",
                error="Private staging failed or quote expired. No job submitted.",
            )
            return req.key
        plan["state"] = "submission uncertain"
        save(path / "remote.json", plan)
        try:
            plan["job_id"] = dispatch(api, plan)
        except Exception:
            return req.key
        plan["state"] = "submitted"
        save(path / "remote.json", plan)
    return req.key


def reconcile(api: Any, plan: Row) -> None:
    """Only attach to a unique, matching labeled job in the original namespace."""
    if api.whoami()["name"] != plan["account"]:
        raise ValueError("Switch to the original HF account")
    if not plan["job_id"]:
        jobs = [
            j
            for j in api.list_jobs(
                namespace=plan["account"], labels={"gradient-gym": plan["key"]}
            )
            if (j.labels or {}).get("gradient-gym") == plan["key"]
        ]
        if len(jobs) != 1:
            raise ValueError(
                "Uncertain submission. Inspect Jobs manually; no automatic retry."
            )
        plan["job_id"] = jobs[0].id


def sync(api: Any, path: Path, cancel: bool = False) -> Row:
    """Pull provider status and missing measurements, preserving pending cancellation."""
    with component(path, ".live/monitor.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        record = load_manifest(path)
        remote = component(path, "remote.json")
        plan = read(remote)
        if record.status != "running":
            return plan
        reconcile(api, plan)
        args = {"namespace": plan["account"], "job_id": plan["job_id"]}
        job = api.inspect_job(**args)
        if (job.labels or {}).get("gradient-gym") != record.run_id:
            raise ValueError("Provider identity mismatch")
        state = job.status.stage
        if getattr(job, "started_at", None):
            end = job.finished_at.timestamp() if job.finished_at else time.time()
            plan["elapsed_seconds"] = max(0, int(end - job.started_at.timestamp()))
        terminal = state in {"COMPLETED", "CANCELED", "DELETED", "ERROR"}
        plan.update(state=state, observed=int(time.time()), released=terminal)
        if cancel and not terminal and not plan["cancel_pending"]:
            api.cancel_job(**args)
            plan["cancel_pending"] = True
        if terminal:
            plan["cancel_pending"] = False
        save(remote, plan)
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
        if terminal:
            writer = ExperimentWriter.attach(path)
            writer.clock = 0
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
                        return plan
                    writer.finish(
                        "failed",
                        error="HF completed but the receipt was still missing after 5 minutes. Inspect the private bucket.",
                    )
                    return plan
                except ReceiptError as exc:
                    writer.finish("failed", error=str(exc))
                    return plan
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
                    return plan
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
                writer.finish(
                    "failed", error="HF job " + state + "; inspect provider logs"
                )
        return plan
