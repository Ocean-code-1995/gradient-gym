"""Resolve immutable local training parents independently of evaluation lineage."""

from pathlib import Path

from gradient_gym.artifacts.layout import component, file, locate
from gradient_gym.artifacts.manifest import fingerprint, load_manifest
from gradient_gym.artifacts.storage import Row, candidate_digest, read
from gradient_gym.config.models.recipe import Model


def verified_parent(root: Path, key: str) -> tuple[Path, Row, str]:
    """Reject missing, changed or unsealed weights before local continuation."""
    path = locate(key, root)
    manifest = load_manifest(path)
    if manifest.status != "succeeded" or manifest.run_id != key:
        raise ValueError("Choose a completed training run")
    sealed = {a.path: a.sha256 for a in manifest.artifacts}

    def record(p: Path) -> Row:
        if sealed.get(str(p.relative_to(path))) != fingerprint(p):
            raise ValueError("Unverified training record")
        return read(p)

    perf = record(file(path, "training.json"))
    expected = perf.get("candidate_digest")
    if not perf.get("weight_update") or not expected:
        raise ValueError("No verified weight update")
    if component(path, "remote.json").exists():
        weights = component(root, "downloads/" + key)
        cfg = record(component(path, "request.json"))["recipe"]
    else:
        weights = file(path, "candidate")
        cfg = record(file(path, "resolved.json"))
    if not weights.is_dir() or candidate_digest(weights) != expected:
        raise ValueError(
            "Missing or changed weights; verify or download the checkpoint"
        )
    return weights, cfg, expected


def starting_weights(root: Path, model: Model) -> Path:
    """Bind a child to the exact starting tensors and original tokenizer identity."""
    if not model.parent:
        raise ValueError("Missing training parent")
    weights, cfg, expected = verified_parent(root, model.parent.run_id)
    if (
        expected != model.parent.digest
        or cfg["model"]["name"] != model.name
        or cfg["model"]["revision"] != model.revision
    ):
        raise ValueError("Checkpoint identity changed")
    return weights
