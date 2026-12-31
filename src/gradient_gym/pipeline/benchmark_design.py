"""Preflight and bind both evaluation arms before approving compute."""

import re
from pathlib import Path

from gradient_gym.artifacts.layout import locate
from gradient_gym.artifacts.manifest import fingerprint
from gradient_gym.artifacts.storage import Row, digest, read
from gradient_gym.evaluation.sandbox import ready_image as image_id
from gradient_gym.evaluation.scoring import SCORING_POLICY, select_tests
from gradient_gym.execution import benchmark
from gradient_gym.execution.deployment import IMAGE, ROOT
from gradient_gym.execution.providers.contracts import Services

from .benchmark_models import Pair, classify, local_weights, resolve_model
from .evidence import verified_source
from .observations import observations


def public(item: Row) -> None:
    """Resolve public weights without forwarding any user credential."""
    from huggingface_hub import HfApi, hf_hub_download

    repo = item["repository"]
    info = HfApi(token=False).model_info(repo, revision=item["revision"])
    names = {f.rfilename for f in info.siblings or []}
    if (
        not info.sha
        or not re.fullmatch("[a-f0-9]{40}", info.sha)
        or "tokenizer.json" not in names
        or "adapter_config.json" in names
        or not any(n.endswith(".safetensors") and "/" not in n for n in names)
    ):
        raise ValueError("Require standalone public safetensors and tokenizer")
    config = read(
        Path(hf_hub_download(repo, "config.json", revision=info.sha, token=False))
    )
    if config.get("model_type") != "qwen3" or config.get("quantization_config"):
        raise ValueError("Choose an unquantized Qwen3 checkpoint")
    item["revision"] = info.sha
    if item["base"]:
        item["base"] = info.sha


def local_path(root: Path, item: Row) -> Path:
    """Locate existing local weights without downloading a new model."""
    source = local_weights(root, item)
    if source == item.get("repository"):
        from huggingface_hub import snapshot_download

        source = snapshot_download(
            source, revision=item["revision"], local_files_only=True, token=False
        )
    path = Path(source)
    if not (path / "config.json").exists() or not list(path.glob("*.safetensors")):
        raise ValueError("Download both checkpoints before local evaluation")
    return path


def reference_rows(root: Path, key: str, protocol: Row) -> list[Row]:
    """Permit reuse only from fully verified, identical reference evidence."""
    path = locate(key, root)
    _, prior, course = verified_source(path)
    if course or prior != protocol:
        raise ValueError("Reference or benchmark settings changed; disable reuse")
    return [
        {k: v for k, v in r.items() if k != "score"}
        for r in observations(path)
        if r["role"] == "base"
    ]


def scorer_versions() -> list[str]:
    """Bind scoring retries to the same code and dependency lock."""
    from gradient_gym.evaluation import diagnostics, sandbox, scoring, seeds

    return [
        fingerprint(Path(diagnostics.__file__)),
        fingerprint(Path(sandbox.__file__)),
        fingerprint(Path(scoring.__file__)),
        fingerprint(Path(seeds.__file__)),
        fingerprint(ROOT / "uv.lock"),
        fingerprint(Path(benchmark.__file__)),
        fingerprint(Path(__file__).with_name("benchmark_scoring.py")),
    ]


# Only the pre-memory-diagnostics release may migrate. All generation, seed,
# test selection and dependency fingerprints must still match exactly.
_PREVIOUS = (
    "08b34ea37b1deec1e9a46b686a25f1a8a818f604461b0ee884958d3947257beb",
    "2d1c500c1fd36ca4fb69931dfe1cd4674395b852dc62a859569b89fe3cc7ce5c",
    "0a7d9be7f66289a45046659905d11845e6c9e9cdf6dee1e83748160878947482",
)


def scoring_design(original: Row) -> Row:
    """Record a fresh two-sided rescore without rewriting generation provenance."""
    versions = scorer_versions()
    p = original["protocol"]
    old = p["software"]
    if old == versions:
        return original
    if original.get("reuse") or old != [*_PREVIOUS[:2], *versions[2:6], _PREVIOUS[2]]:
        raise ValueError("Restore original scoring software.")
    return {
        **original,
        "protocol": {**p, "software": versions, "generation_software": old},
    }


def design(
    root: Path,
    pair: Pair,
    profile: str,
    source: str | None,
    hardware: str,
    api: Services | None = None,
    account: str = "",
) -> Row:
    """Freeze generation, dataset, scoring and hardware for a paired review."""
    try:
        image = image_id()
    except RuntimeError as exc:
        raise ValueError(str(exc)) from exc
    ref, cand = (resolve_model(root, key) for key in [pair.reference, pair.candidate])
    if source != (cand["id"] if cand.get("group") else None):
        raise ValueError("Candidate source mismatch")
    for item in [ref, cand]:
        if item["location"] == "Public Hub":
            public(item)
        if not api:
            local_path(root, item)
        elif item["location"] != "Public Hub":
            from .remote_results import validate_files

            if item["location"] != "Private Hub":
                raise ValueError("Local checkpoints require local compute")
            saved = read(locate(item["id"], root) / "remote.json")
            if saved["account"] != account or not saved["repo"].startswith(
                account + "/"
            ):
                raise ValueError("Wrong checkpoint owner")
            validate_files(api, saved)
            item["files"] = saved["files"]
    kind = classify(ref, cand)
    questions = benchmark.tasks(8 if profile == "quick" else 257)
    for task in questions:
        select_tests(task)
    protocol = {
        "benchmark": "MBPP single-turn v1",
        "dataset_revision": benchmark.REVISION,
        "reference": ref,
        "tasks": digest(questions),
        "ids": [q["task_id"] for q in questions],
        "profile": profile,
        "attempts": 1 if profile == "quick" else 3,
        "seed": pair.seed,
        "scoring_policy": SCORING_POLICY,
        "image": image,
        "hardware": hardware,
        "runtime": IMAGE if api else "local",
        "software": scorer_versions(),
        "prompt": digest(benchmark.PROMPT),
        "generation": {
            "temperature": pair.temperature,
            "top_p": 0.95,
            "top_k": 20,
            "do_sample": True,
            "max_new_tokens": pair.max_tokens,
            "repetition_penalty": 1.0,
        },
    }
    reuse = digest(reference_rows(root, pair.reuse, protocol)) if pair.reuse else None
    return {
        "device": "cuda:0" if api else hardware.split("|")[0],
        "reference": ref,
        "candidate": cand,
        "classification": kind,
        "protocol": protocol,
        "reuse": reuse,
        "previous": pair.reuse,
        "previews": pair.previews,
    }
