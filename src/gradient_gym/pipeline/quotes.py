"""Read-only remote planning. Rebuild the entire quote before dispatch."""

import hashlib
import re
import time
import uuid
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from gradient_gym.artifacts.layout import check_destination, locate, slug
from gradient_gym.artifacts.manifest import load_manifest
from gradient_gym.artifacts.storage import Row, digest, read, redact
from gradient_gym.config.methods import validate_training_method
from gradient_gym.config.models.recipe import Recipe
from gradient_gym.config.profiles import resolve_profile
from gradient_gym.data.loaders.mbpp import (
    COURSE,
    MBPP,
    course_group_count,
)
from gradient_gym.data.splitting.grouped import allocate_groups
from gradient_gym.execution.deployment import COURSE_REV, COURSE_SHA, IMAGE, bundle
from gradient_gym.execution.providers.huggingface import (
    catalog,
    private_model,
    writer_token,
)


class Request(BaseModel):
    """The same immutable request shape for CLI and dashboard."""

    model_config = ConfigDict(extra="forbid", strict=True)
    recipe: Recipe
    profile: Literal["quick", "development"] = "quick"
    stage: Literal["probe", "training", "evaluation"]
    source: str | None = Field(None, pattern="^[a-f0-9]{32}$")
    key: str = Field(default_factory=lambda: uuid.uuid4().hex, pattern="^[a-f0-9]{32}$")
    issued: int = Field(default_factory=lambda: int(time.time()))


def validate(req: Request) -> None:
    """Reject incompatible stages before contacting a provider."""
    cfg = req.recipe
    validate_training_method(cfg.training.method)
    slug(cfg.experiment.name)
    slug(cfg.experiment.run_name or req.stage)
    if not 0 <= time.time() - req.issued < 300:
        raise ValueError("Expired review. Refresh the quote.")
    if cfg.execution.provider != "huggingface" or not cfg.execution.budget:
        raise ValueError("Select Hugging Face Jobs and a positive budget")
    if cfg.artifacts.output_dir or redact(req.model_dump()) != req.model_dump():
        raise ValueError("Remove secrets and use an approved output root")
    if (
        cfg.data.dataset != COURSE
        or cfg.model.name != "Qwen/Qwen3-1.7B"
        or cfg.training.optimizer != "adamw_torch"
    ):
        raise ValueError("Remote preset requires Qwen3-1.7B, course traces and AdamW")
    if (
        req.profile == "quick"
        and req.stage == "training"
        and not cfg.data.split.validation
    ):
        raise ValueError("Quick requires a validation split")
    if cfg.data.split.test:
        raise ValueError("Reserve no local test groups for the course preset")
    if req.stage == "training" and cfg.artifacts.save.prepared_dataset:
        raise ValueError(
            "Set artifacts.save.prepared_dataset: false. Prepared traces stay on the worker."
        )
    if req.stage == "training" and not cfg.artifacts.save.checkpoints:
        raise ValueError("Enable private checkpoint retention")
    if req.stage == "evaluation":
        if not req.source or not cfg.evaluation:
            raise ValueError("Select a verified training run and Fundamentals protocol")
    elif req.source:
        raise ValueError("Source is for evaluation only")


def pinned(value: str) -> str:
    if not re.fullmatch("[a-f0-9]{40}", value or ""):
        raise ValueError("Missing immutable revision")
    return value


def resolve_inputs(api: Any, root: Path, req: Request, account: str) -> Row:
    """Check personal ownership, pinned dependencies and candidate lineage."""
    cfg = req.recipe.model_copy(deep=True)
    model = cfg.artifacts.model
    repo = model.repository if model and req.stage != "probe" else None
    extra: Row = {}
    if req.stage != "probe":
        if not repo or not repo.startswith(account + "/"):
            raise ValueError("Choose a private model in your own namespace")
        if req.stage == "evaluation":
            assert req.source
            path = locate(req.source, root)
            saved = read(path / "remote.json")
            if (
                load_manifest(path).status != "succeeded"
                or saved["stage"] != "training"
                or saved["repo"] != repo
                or saved["account"] != account
                or saved["profile"] != req.profile
            ):
                raise ValueError("Select a successful private training job")
            original = Recipe.model_validate(saved["recipe"])
            if original.model_dump(exclude={"execution"}) != cfg.model_dump(
                exclude={"execution"}
            ):
                raise ValueError("Evaluation must use the saved training configuration")
            extra.update(revision=pinned(saved["revision"]), files=saved["files"])
            private_model(api, repo, extra["revision"])
        else:
            info = private_model(api, repo)
            if any(f.rfilename != ".gitattributes" for f in info.siblings):
                raise ValueError("Use an empty private output repository")
            api.auth_check(repo_id=repo, write=True, token=writer_token())
            extra["initial"] = info.sha
        cfg.model.revision = pinned(
            api.model_info(cfg.model.name, revision=cfg.model.revision).sha
        )
        cfg.data.revision = pinned(
            api.dataset_info(COURSE, revision=cfg.data.revision).sha
        )
        cfg.data.benchmark_revision = pinned(
            api.dataset_info(MBPP, revision=cfg.data.benchmark_revision).sha
        )
        if req.stage == "training":
            effective = resolve_profile(cfg, req.profile)
            extra["effective"] = effective.model_dump()
        if req.stage == "training" and req.profile == "quick":
            count = course_group_count(cfg.data.revision)
            allocate_groups(count, cfg.data.split, effective)
            extra["training_groups"] = count
    return {
        **req.model_dump(),
        "receipt_version": 1,
        "recipe": cfg.model_dump(),
        "repo": repo,
        "account": account,
        "course_revision": COURSE_REV,
        "course_sha": COURSE_SHA,
        **extra,
    }


def request_identity(root: Path, req: Request) -> str:
    """Bind retries to the submitted request before resolving mutable Hub revisions."""
    return digest([str(root.resolve()), req.model_dump()])


def review(api: Any, root: Path, req: Request) -> tuple[Row, bytes]:
    """Resolve a single paid stage. No reservation or remote writes."""
    validate(req)
    check_destination(root)
    execution = req.recipe.execution
    spec = execution.evaluation if req.stage == "evaluation" else execution.training
    if not spec or spec.minutes > 1440:
        raise ValueError("Choose hardware and timeout up to 24h")
    data = catalog(api)
    account = data["account"]
    if not account:
        raise ValueError("Run hf auth login first")
    if data["credits"] is None:
        raise ValueError("Read billing permission required to verify credits")
    if any(
        (job.labels or {}).get("gradient-gym") == req.key
        for job in api.list_jobs(namespace=account, labels={"gradient-gym": req.key})
    ):
        raise ValueError(
            "Request already exists on Hugging Face. Sync the original run."
        )
    offer = next((o for o in data["offers"] if o["sku"] == spec.hardware), None)
    if (
        not offer
        or offer["count"] != 1
        or offer["stock"] not in ("available", "low")
        or not offer["hourly"]
    ):
        raise ValueError("Select an available priced single GPU")
    minimum = {"training": 40, "evaluation": 24, "probe": 1}[req.stage]
    if (offer["vram"] or 0) < minimum or offer["gpu"].upper() in ("T4", "V100"):
        raise ValueError("Insufficient or unknown VRAM or incompatible BF16 GPU")
    minutes = 5 if req.stage == "probe" else spec.minutes
    exposure = round(offer["hourly"] * minutes / 60, 8)
    assert execution.budget
    if exposure > execution.budget.max_estimated_cost_usd:
        raise ValueError("Timeout exposure exceeds budget")
    if data["credits"] < exposure:
        raise ValueError("Insufficient credits for timeout exposure")
    payload = resolve_inputs(api, root, req, account)
    archive, names = bundle(payload)
    estimate = (
        30
        if req.stage == "evaluation" and offer["gpu"] == "L4"
        else 12
        if req.stage == "training"
        and req.profile == "development"
        and offer["gpu"] == "A100"
        else None
    )
    plan = {
        **payload,
        "request_identity": request_identity(root, req),
        "image": IMAGE,
        "sha256": hashlib.sha256(archive).hexdigest(),
        "bucket": account + "/gg-" + req.key,
        "sku": spec.hardware,
        "gpu": offer["gpu"],
        "minutes": minutes,
        "hourly": offer["hourly"],
        "exposure": exposure,
        "estimate": round(estimate * offer["hourly"] / 60, 4) if estimate else None,
        "expires": req.issued + 300,
        "bytes": len(archive),
        "bundle_files": names,
        "stock": offer["stock"],
        "vram": offer["vram"],
    }
    return {
        **plan,
        "approval": digest([str(root.resolve()), plan]),
        "credits": data["credits"],
    }, archive
