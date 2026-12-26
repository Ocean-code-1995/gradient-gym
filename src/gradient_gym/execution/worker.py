"""Single-stage CUDA worker; never delegates to another job."""

import os
from pathlib import Path

from huggingface_hub import HfApi

from gradient_gym.artifacts import ExperimentWriter
from gradient_gym.artifacts.layout import file
from gradient_gym.artifacts.manifest import fingerprint
from gradient_gym.artifacts.storage import Row, emit, events, read
from gradient_gym.config.models.execution import Execution
from gradient_gym.config.models.recipe import Recipe
from gradient_gym.execution.diagnostics import probe
from gradient_gym.execution.launch import publish
from gradient_gym.execution.providers.huggingface import private_model
from gradient_gym.pipeline.preparation import prepare
from gradient_gym.training.sft import train


def upload(path: Path, job: Row, secret: str) -> Row:
    """Check empty destination, immutable upload and a fresh safe reload."""
    from transformers import AutoModelForCausalLM, AutoTokenizer

    api = HfApi(token=secret, endpoint="https://huggingface.co")
    repo = job["repo"]
    folder = file(path, "candidate")
    files = {
        f.name: fingerprint(f)
        for f in folder.iterdir()
        if f.is_file()
        and f.suffix in {".json", ".safetensors", ".jinja", ".txt", ".model"}
    }
    if not any(n.endswith(".safetensors") for n in files):
        raise ValueError("Missing safe weights")
    info = private_model(api, repo)
    if info.sha != job["initial"] or any(
        f.rfilename != ".gitattributes" for f in info.siblings
    ):
        raise ValueError("Destination changed")
    revision = api.upload_folder(
        repo_id=repo,
        folder_path=folder,
        allow_patterns=list(files),
        parent_commit=info.sha,
    ).oid
    private_model(api, repo, revision)
    AutoTokenizer.from_pretrained(repo, revision=revision, token=secret)
    AutoModelForCausalLM.from_pretrained(
        repo, revision=revision, token=secret, use_safetensors=True, dtype="auto"
    )
    return {"files": files, "revision": revision}


def main() -> None:
    """Reuse preparation and full SFT without calling the Docker scorer."""
    import torch
    import trl

    secret = os.environ.pop("GG_UPLOAD", "")
    job = read(Path("job.json"))
    cfg = Recipe.model_validate(job["recipe"])
    if cfg.execution.provider != "huggingface":
        raise ValueError("Expected a reviewed Hugging Face Jobs recipe")
    placement = Execution(device="cuda")
    if job["stage"] == "training" and not secret:
        raise ValueError("Missing output credential")
    if (
        not torch.cuda.is_available()
        or torch.cuda.device_count() != 1
        or not torch.cuda.is_bf16_supported()
    ):
        raise RuntimeError("One BF16 CUDA GPU required")
    writer = ExperimentWriter(cfg.experiment.name, key=job["key"])
    path = writer.path
    os.environ["GG_EVENT_STREAM"] = "/output"
    result: Row = {
        "key": writer.run_id,
        "probe": probe(placement),
        "trl": trl.__version__,
        "cuda": torch.version.cuda,
    }
    emit(
        path,
        "probe",
        device=torch.cuda.get_device_name(0),
        precision="bf16",
        vram=torch.cuda.get_device_properties(0).total_memory,
    )
    if job["stage"] == "training":
        profile = job["profile"]
        report = prepare(path, cfg, profile)
        if report["release_changed"]:
            raise ValueError("Course dataset changed; review the pinned release")
        train(path, profile == "quick", worker_cuda=True)
        result.update(upload(path, job, secret))
        result["metadata"] = {
            name: read(path / name)
            for name in (
                "training/performance.json",
                "training/parameters.json",
                "data/split.json",
                "data/quality.json",
                "data/fingerprints.json",
                "data/dataset.json",
            )
        }
    result["events"] = events(path)
    publish(result)


if __name__ == "__main__":
    main()
