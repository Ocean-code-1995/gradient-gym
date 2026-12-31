"""Resume isolated Standard scoring without any job-submission capability."""

import tempfile
import time
from pathlib import Path
from typing import Literal

from gradient_gym.artifacts import scoring_receipts as cache
from gradient_gym.artifacts.layout import component, file, identity, locate
from gradient_gym.artifacts.manifest import fingerprint, load_manifest
from gradient_gym.artifacts.scoring_progress import restore
from gradient_gym.artifacts.storage import Row, digest, read, save
from gradient_gym.artifacts.writer import ExperimentWriter
from gradient_gym.evaluation.sandbox import ready_image
from gradient_gym.execution.providers.contracts import Services

from .benchmark_design import reference_rows, scoring_design
from .benchmark_scoring import validate
from .eligibility import _sealed_json
from .processes import launch

Action = Literal["status", "check", "retry", "discard", "restore"]


def _source(path: Path) -> Row:
    rec = load_manifest(path)
    if rec.status == "running":
        raise ValueError("Wait for scoring or recover a stopped worker first")
    name = (
        "remote.json" if component(path, "remote.json").exists() else "benchmark.json"
    )
    return _sealed_json(path, component(path, name), rec)


def _restore(api: Services, plan: Row, folder: Path, expires: float) -> None:
    key = plan["key"]
    if (
        plan.get("state") != "COMPLETED"
        or not plan.get("released")
        or api.jobs.account() != plan["account"]
        or plan["bucket"] != api.transfers.destination(plan["account"], key)
    ):
        raise ValueError("Original private receipt unavailable")
    with tempfile.TemporaryDirectory() as temp:
        api.transfers.receipt(plan["bucket"], Path(temp))
        result = component(Path(temp), "result.json")
        if fingerprint(result) != component(Path(temp), "sha256").read_text().strip():
            raise ValueError("Receipt checksum mismatch")
        data = read(result)
    validate(plan, data)
    if digest(data) != plan["receipt_digest"]:
        raise ValueError("Original receipt changed")
    cache.retain(folder, data, expires)


def _start(source: Path, folder: Path, plan: Row) -> str:
    root = source.parents[3]
    record = load_manifest(source)
    req = _sealed_json(source, component(source, "request.json"), record)
    writer = ExperimentWriter(
        record.experiment,
        "Standard · Scoring replay",
        root_dir=root,
        seed=plan["design"]["protocol"]["seed"],
        parent_run=req.get("source"),
    )
    writer.start()
    try:
        writer.log_config(req["recipe"])
        save(writer.path / "request.json", req)
        save(
            writer.path / "benchmark.json",
            {k: plan[k] for k in ("key", "design", "receipt_digest")}
            | {"replay_of": plan["key"]},
        )
        cache.private_save(
            folder, "index.json", {**cache.metadata(folder), "attempt": writer.run_id}
        )
        save(file(writer.path, "pid.json"), launch(writer.path, root, writer.run_id))
    except Exception:
        writer.finish("failed", error="Could not start local scoring replay")
        raise
    return writer.run_id


def recover_scoring(
    path: Path, action: Action = "status", api: Services | None = None
) -> Row:
    """Inspect or explicitly retry one immutable receipt in the selected root."""
    root = path.parents[3]
    plan = _source(path)
    key = plan.get("replay_of", identity(path))
    source = locate(key, root)
    if path != source:
        plan = _source(source)
    result: Row = {
        "source": key,
        "state": "unavailable",
        "cleanup": plan.get("cleanup"),
    }
    rec = load_manifest(source)
    if (
        rec.status not in ("failed", "interrupted", "cancelled")
        or not plan.get("receipt_digest")
        or not plan.get("design")
        or plan["key"] != key
    ):
        return result
    try:
        with cache.claim(root, key, blocking=False) as folder:
            state = cache.metadata(folder)
            attempt = state.get("attempt")
            if attempt:
                status = load_manifest(locate(attempt, root)).status
                if status in ("running", "succeeded"):
                    return {**result, "state": status, "attempt": attempt}
            expiry = state.get(
                "expires", (rec.completed_at or rec.created_at).timestamp() + cache.TTL
            )
            result["expires"] = expiry
            if state.get("removed") or time.time() >= expiry:
                return {**result, "state": state.get("removed", "expired")}
            if action == "discard":
                cache.remove(folder, "discarded")
                return {**result, "state": "discarded"}
            if not component(folder, "answers.json").exists():
                if not plan.get("bucket") or plan.get("cleanup") in (
                    "removed",
                    "absent",
                ):
                    return result
                if action != "restore" or not api:
                    return {**result, "state": "restorable"}
                _restore(api, plan, folder, expiry)
            data = cache.answers(folder, plan["receipt_digest"])
            validate(plan, data)
            try:
                d = scoring_design(plan["design"])
                progress = restore(folder, digest([plan["receipt_digest"], d]))
            except (ValueError, KeyError, TypeError):
                return {
                    **result,
                    "state": "blocked",
                    "reason": "Scoring software or saved progress changed. Check the original receipt.",
                }
            result.update(
                completed=len(progress["results"]),
                total=len(data["answers"]),
                failure=progress["failure"],
                rescore=d != plan["design"],
            )
            if action == "status":
                return {**result, "state": "cached"}
            p = d["protocol"]
            if (
                d["reuse"]
                and digest(reference_rows(root, d["previous"], p)) != d["reuse"]
            ):
                raise ValueError("Reference scores changed")
            try:
                ready_image(p["image"])
            except RuntimeError as exc:
                return {**result, "state": "blocked", "reason": str(exc)}
            if action == "retry":
                return {
                    **result,
                    "state": "running",
                    "attempt": _start(source, folder, plan),
                }
            return {**result, "state": "ready"}
    except BlockingIOError:
        return {
            **result,
            "state": "busy",
            "attempt": cache.metadata(component(root, ".scoring/" + key)).get(
                "attempt"
            ),
        }
