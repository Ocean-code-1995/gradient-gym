"""Register a reviewed attempt before staging; dispatch at most once."""

import fcntl
import os
import time
import uuid
from pathlib import Path
from typing import Any

from huggingface_hub.errors import BucketNotFoundError

from gradient_gym.artifacts import ExperimentWriter
from gradient_gym.artifacts.layout import component, locate
from gradient_gym.artifacts.storage import Row, emit, read, save
from gradient_gym.config.profiles import EffectiveProfile
from gradient_gym.execution.deployment import dispatch, stage_bundle

from .quotes import Request, request_identity, review


def _persist_intent(path: Path, plan: Row) -> None:
    """Flush the atomic state replacement before the next external side effect."""
    target = path / "remote.json"
    save(target, plan)
    with target.open("rb") as stream:
        os.fsync(stream.fileno())
    directory = os.open(path, os.O_RDONLY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def _existing(path: Path, req: Request, approval: str) -> str:
    """A replay may return an existing attempt but must never recreate it."""
    try:
        plan = read(component(path, "remote.json"))
    except (OSError, ValueError):
        raise ValueError(
            "Missing or unreadable attempt state; inspect Jobs before retrying"
        ) from None
    if (
        not isinstance(plan, dict)
        or plan.get("key") != req.key
        or plan.get("approval") != approval
        or plan.get("request_identity") != request_identity(path.parents[3], req)
    ):
        raise ValueError("Request key already used for a different review")
    return req.key


def fail_staging(api: Any, writer: ExperimentWriter, plan: Row) -> None:
    """Remove only a provably owned private staging bucket before dispatch."""
    remote = writer.path / "remote.json"
    plan["state"] = "deployment failed"
    save(remote, plan)
    bucket = plan["bucket"]
    cleanup = "inspect manually"
    try:
        if (
            api.whoami()["name"] == plan["account"]
            and bucket == f"{plan['account']}/gg-{writer.run_id}"
        ):
            info = api.bucket_info(bucket)
            if (
                info.private
                and info.id == bucket
                and info.description == plan["staging_owner"]
            ):
                api.delete_bucket(bucket, missing_ok=True)
                cleanup = "removed"
    except BucketNotFoundError:
        cleanup = "absent"
    except Exception:
        # Never infer ownership or successful deletion from a provider error.
        pass
    plan["cleanup"] = cleanup
    save(remote, plan)
    writer.finish(
        "failed",
        error=f"Private staging interrupted or expired. No job submitted. Bucket {bucket}: {cleanup}.",
    )


def submit_remote(api: Any, root: Path, req: Request, approval: str) -> str:
    """Persist one intent before any side effect. Never resubmit on ambiguity."""
    root = root.resolve()
    try:
        path = locate(req.key, root)
    except FileNotFoundError:
        pass
    else:
        return _existing(path, req, approval)
    plan, data = review(api, root, req)
    if plan["approval"] != approval or time.time() >= plan["expires"]:
        raise ValueError("Quote or inputs changed. Review again.")
    exp = req.recipe.experiment
    try:
        writer = ExperimentWriter(
            exp.name,
            exp.run_name or req.stage,
            root_dir=root,
            key=req.key,
            seed=exp.seed,
            tags=exp.tags,
            parent_run=req.source,
        )
    except FileExistsError:
        return _existing(locate(req.key, root), req, approval)
    path = writer.path
    with component(path, ".live/monitor.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        _register(writer, req, plan)
        try:
            stage_bundle(api, plan, data)
            if (
                api.whoami()["name"] != plan["account"]
                or time.time() >= plan["expires"]
            ):
                raise ValueError("Account or expiry changed during staging")
        except Exception:
            fail_staging(api, writer, plan)
            return req.key
        plan.update(state="submission uncertain", dispatch_attempted=True)
        _persist_intent(path, plan)
        try:
            job_id = dispatch(api, plan)
        except Exception:
            return req.key
        plan.update(state="submitted", job_id=job_id)
        _persist_intent(path, plan)
    return req.key


def _register(writer: ExperimentWriter, req: Request, plan: Row) -> None:
    path = writer.path
    plan.pop("credits")
    plan.update(
        state="staging",
        job_id=None,
        cancel_pending=False,
        released=False,
        dispatch_attempted=False,
        staging_owner="Gradient Gym staging " + uuid.uuid4().hex,
    )
    _persist_intent(path, plan)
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
    emit(path, "deployment", status="queued")
