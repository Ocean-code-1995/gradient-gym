"""Single-stage CUDA worker; never delegates to another job."""

import os
import shutil
import tempfile
from pathlib import Path

from huggingface_hub import HfApi

from gradient_gym.artifacts import ExperimentWriter
from gradient_gym.artifacts.manifest import fingerprint
from gradient_gym.artifacts.storage import Row, emit, events, read
from gradient_gym.config.models.execution import Execution
from gradient_gym.config.models.recipe import Recipe
from gradient_gym.config.profiles import EffectiveProfile
from gradient_gym.execution.diagnostics import probe
from gradient_gym.execution.launch import publish
from gradient_gym.execution.providers.huggingface.hub import private_model
from gradient_gym.pipeline.preparation import prepare
from gradient_gym.pipeline.training import run_training


def upload(folder: Path, job: Row, secret: str, path: Path) -> Row:
    """Check empty destination, immutable upload and a fresh safe reload."""
    from transformers import AutoModelForCausalLM, AutoTokenizer

    api = HfApi(token=secret, endpoint="https://huggingface.co")
    repo = job["repo"]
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
    from gradient_gym.artifacts.events.lifecycle import phase

    with (
        phase(path, "checkpoint_upload", "artifacts"),
        tempfile.TemporaryDirectory(dir=path) as staging,
    ):
        patterns = list(files)
        if job["recipe"]["training"]["selection"]["strategy"] == "lora":
            staged = Path(staging)
            for name in files:
                os.link(folder / name, staged / name)
            shutil.copytree(path / "adapter", staged / "adapter")
            patterns.extend(
                ["adapter/adapter_config.json", "adapter/adapter_model.safetensors"]
            )
            folder = staged
        revision = api.upload_folder(
            repo_id=repo,
            folder_path=folder,
            allow_patterns=patterns,
            parent_commit=info.sha,
        ).oid
    with phase(path, "checkpoint_reload", "artifacts"):
        private_model(api, repo, revision)
        AutoTokenizer.from_pretrained(repo, revision=revision, token=secret)
        AutoModelForCausalLM.from_pretrained(
            repo, revision=revision, token=secret, use_safetensors=True, dtype="auto"
        )
    return {"files": files, "revision": revision}


def main() -> None:
    """Reuse preparation and selected SFT without calling the Docker scorer."""
    import torch
    import trl

    secret = os.environ.pop("GG_UPLOAD", "")
    job = read(Path("job.json"))
    cfg = Recipe.model_validate(job["recipe"])
    if cfg.execution.provider != "huggingface":
        raise ValueError("Expected a reviewed Hugging Face Jobs recipe")
    from gradient_gym.execution.capabilities import remote_issues

    if issues := remote_issues(cfg, job["profile"])[job["stage"]]:
        raise ValueError(issues[0]["reason"])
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
        "version": job["receipt_version"],
        "stage": job["stage"],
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
        profile = EffectiveProfile.model_validate(job["effective"])
        if profile.profile != job["profile"]:
            raise ValueError("Mismatched training profile")
        result["effective"] = profile.model_dump()
        reviewed_groups = job.get("training_groups")
        if profile.profile == "quick" and (
            type(reviewed_groups) is not int or reviewed_groups < 1
        ):
            raise ValueError("Missing reviewed Quick training task count")
        report = prepare(path, cfg, profile, reviewed_groups=reviewed_groups)
        if report["release_changed"]:
            raise ValueError("Course dataset changed; review the pinned release")
        trained = run_training(path, profile, worker_cuda=True)
        result.update(upload(trained.model_dir, job, secret, path))
        result["metadata"] = {
            name: read(path / name)
            for name in (
                trained.performance_path.relative_to(path).as_posix(),
                "training/parameters.json",
                "data/split.json",
                "data/quality.json",
                "data/fingerprints.json",
                "data/dataset.json",
            )
        }
        if cfg.training.selection.strategy == "lora":
            result["metadata"]["training/adapter.json"] = read(
                path / "training/adapter.json"
            )
    result["events"] = events(path)
    publish(result)


if __name__ == "__main__":
    main()
