"""Resolve evaluation roles independently of a training objective or course preset."""

import re
from pathlib import Path
from typing import Literal

from pydantic import Field

from gradient_gym.artifacts.layout import component, discover, file, locate
from gradient_gym.artifacts.manifest import load_manifest
from gradient_gym.artifacts.storage import Row
from gradient_gym.config.models.recipe import Contract, Recipe
from gradient_gym.execution.capabilities import remote_issues, supported_models
from gradient_gym.models.checkpoints import verified_parent

from .eligibility import _sealed_json


class Pair(Contract):
    """Accept run IDs or public Hub IDs, never browser filesystem paths."""

    previews: bool = False
    reference: str
    candidate: str
    reuse: str | None = None
    seed: int = Field(42, ge=0, lt=2**32)
    temperature: float = Field(0.8, gt=0, le=2)
    max_tokens: Literal[256, 512, 1024] = 512


def model_label(recipe: Row) -> str:
    """Lead with the actual architecture even when a run has a custom label."""
    training = recipe["training"]
    selection = training.get("selection", {})
    policy = selection.get("policy", selection)
    strategy = policy.get("strategy", "full")
    label = {
        "lora": f"LoRA r{policy.get('rank')}",
        "spectrum": f"Spectrum {policy.get('top_percent')}%",
        "random": "Random control",
    }.get(strategy, strategy.replace("_", " ").title())
    return f"{recipe['model']['name'].split('/')[-1]} · {training['method'].upper()} · {label} · Seed {recipe['experiment']['seed']}"


def checkpoint(path: Path) -> Row:
    """Project sealed training metadata only; never download or open tensors for browsing."""
    record = load_manifest(path)
    if record.status != "succeeded":
        raise ValueError("Training did not complete")
    req = _sealed_json(path, component(path, "request.json"), record)
    if req["action"] not in ("training", "run", "resume") or req["profile"] == "smoke":
        raise ValueError("Select a completed training run")
    cloud = req["action"] == "training"
    remote = _sealed_json(path, component(path, "remote.json"), record) if cloud else {}
    cfg = (
        remote["recipe"]
        if cloud
        else _sealed_json(path, file(path, "resolved.json"), record)
    )
    model = cfg["model"]
    perf = _sealed_json(path, file(path, "training.json"), record)
    if not perf["weight_update"] or not re.fullmatch("[a-f0-9]{40}", model["revision"]):
        raise ValueError("Missing pinned training provenance")
    if cloud:
        if remote["stage"] != "training" or not re.fullmatch(
            "[a-f0-9]{40}", remote["revision"]
        ):
            raise ValueError("Missing checkpoint revision")
        reason = " ".join(
            i["reason"]
            for i in remote_issues(Recipe.model_validate(cfg), req["profile"])[
                "evaluation"
            ]
        )
    else:
        if not file(path, "candidate").is_dir():
            raise ValueError("Local checkpoint not retained")
        reason = "Course scoring requires a verified Jobs checkpoint."
    params = component(path, "training/parameters.json")
    evidence = _sealed_json(path, params, record) if params.exists() else {}
    return {
        "id": record.run_id,
        "label": model_label(cfg),
        "model": model["name"],
        "base": model["revision"],
        "parent": model.get("parent"),
        "revision": remote.get("revision", perf.get("candidate_digest")),
        "repository": remote.get("repo"),
        "location": "Private Hub" if cloud else "Local",
        "group": record.experiment,
        "run": record.run_name,
        "date": record.created_at.date().isoformat(),
        "profile": req["profile"],
        "parameters": perf["parameters"],
        "trained": evidence.get("trainable_count"),
        "course_blocker": reason,
    }


def catalog(root: Path) -> list[Row]:
    """List distinct original revisions and trained checkpoints in the selected root."""
    result = []
    bases = {name for name in supported_models()}
    for path in discover(root):
        try:
            item = checkpoint(path)
        except (KeyError, ValueError, OSError, TypeError):
            continue
        result.append(item)
        bases.add(item["model"] + "@" + item["base"])
    return [public_identity(name) for name in sorted(bases)] + sorted(
        result, key=lambda r: r["date"], reverse=True
    )


def public_identity(key: str) -> Row:
    """Validate a Hub input; unknown Qwen ancestry must remain exploratory."""
    if (
        not re.fullmatch(
            r"[a-zA-Z0-9_-]+/[a-zA-Z0-9][a-zA-Z0-9_.-]{0,95}(@[a-f0-9]{40})?", key
        )
        or ".." in key
    ):
        raise ValueError("Use owner/model or owner/model@commit")
    repo, _, revision = key.partition("@")
    base = repo in supported_models()
    return {
        "id": key,
        "repository": repo,
        "model": repo,
        "revision": revision or "main",
        "base": revision or "main" if base else None,
        "location": "Public Hub",
        "label": repo.split("/")[-1]
        + (" · Original base" if base else " · External checkpoint"),
    }


def resolve_model(root: Path, key: str) -> Row:
    """Resolve an immutable training source or syntactically valid Hub reference."""
    return (
        checkpoint(locate(key, root))
        if re.fullmatch("[0-9a-f]{32}", key)
        else public_identity(key)
    )


def classify(reference: Row, candidate: Row) -> str:
    """Distinguish known lineage from benchmarks with uncontrolled model differences."""

    def weights(item: Row) -> tuple[str, str]:
        return item.get("repository") or item["id"], item["revision"]

    if weights(reference) == weights(candidate):
        raise ValueError("Choose two different models or revisions")
    if reference.get("base") and all(
        reference.get(k) == candidate.get(k) for k in ("model", "base", "parent")
    ):
        return "matched"
    return "exploratory"


def local_weights(root: Path, item: Row) -> str:
    """Verify the chosen local materialization, including downloaded private candidates."""
    if item["location"] != "Public Hub":
        return str(verified_parent(root, item["id"])[0])
    from gradient_gym.models.library import source

    return source(item["repository"], item["revision"], root)
