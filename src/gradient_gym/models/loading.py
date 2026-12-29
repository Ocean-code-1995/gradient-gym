"""Load one full-weight model per isolated training or evaluation stage.

The worker chooses the role. Placement checks apply to the loaded model;
preflight estimates alone cannot guarantee that a training batch fits.
"""

from pathlib import Path
from typing import Any

from gradient_gym.artifacts.events.lifecycle import phase
from gradient_gym.artifacts.layout import (
    file,
)
from gradient_gym.artifacts.storage import emit
from gradient_gym.config.models.execution import Execution
from gradient_gym.config.models.recipe import Recipe
from gradient_gym.execution.capabilities import describe
from gradient_gym.execution.devices import select_device
from gradient_gym.execution.diagnostics import check_placement


def load_model(
    recipe: Recipe,
    path: Path,
    role: str,
    job: Path | None = None,
    *,
    worker_cuda: bool = False,
) -> tuple[Any, Any]:
    """Load the requested weights and the pinned base tokenizer on one device.

    Args:
        recipe: Resolved model revision and placement policy.
        path: Source run containing the saved candidate for SFT evaluation.
        role: Use "sft" for candidate inference or "base" or "training" for
            the original weights. Both evaluation arms share tokenization.
        job: Destination for placement events, defaulting to the source run.
        worker_cuda: Require CUDA for a Hugging Face training worker only.

    Returns:
        Model and tokenizer after parameter and buffer placement checks.
        MPS and BF16-capable CUDA use bfloat16; other CUDA uses float32.

    Raises:
        ValueError: If the provider and stage disagree or CPU is selected.
        RuntimeError: If the requested accelerator or placement check fails.
    """
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    placement = recipe.execution
    if worker_cuda:
        if placement.provider != "huggingface" or role != "training":
            raise ValueError("CUDA worker requires a Hugging Face training recipe")
        placement = Execution(device="cuda")
    elif placement.provider != "local":
        raise ValueError("Submit remote recipes through Hugging Face Jobs")
    device = select_device(placement, torch)
    if device.type == "cpu":
        raise ValueError("Real experiments require a GPU")
    dtype = (
        torch.bfloat16
        if device.type == "mps" or torch.cuda.is_bf16_supported()
        else torch.float32
    )
    emit(
        job or path,
        role,
        device=str(device),
        hardware=describe(device, torch),
        precision=str(dtype),
    )
    from .library import source

    model_config = recipe.model
    starting = (
        source(model_config.name, model_config.revision, path.parents[3])
        if not worker_cuda and len(path.parents) > 3
        else model_config.name
    )
    with phase(path, "tokenizer_loading", stage=role):
        tokenizer = AutoTokenizer.from_pretrained(
            starting, revision=model_config.revision
        )
    model_source = file(path, "candidate") if role == "sft" else starting
    if model_config.parent and role != "sft":
        from .checkpoints import starting_weights

        model_source = starting_weights(path.parents[3], model_config)
    with phase(path, "weight_loading", stage=role):
        model = AutoModelForCausalLM.from_pretrained(
            model_source,
            revision=model_config.revision if role != "sft" else None,
            dtype=dtype,
            use_safetensors=True,
            attn_implementation="sdpa",
        ).to(device)
        check_placement(model, device)
    return model, tokenizer


def preflight(recipe: Recipe, path: Path) -> None:
    """Check local capacity and prerequisites before allocating model weights.

    The disk and MPS estimates are early rejection criteria, not guarantees.
    A validation split also requires the local Docker evaluation image.
    """
    import shutil

    import torch

    from gradient_gym.evaluation.sandbox import image_id

    if recipe.execution.provider != "local":
        raise ValueError("Checkpoint 1 requires local execution")
    device = select_device(recipe.execution, torch)
    if device.type == "cpu":
        raise ValueError("Real experiments require a GPU")
    large = recipe.model.name.endswith("1.7B")
    size = 1_720_000_000 if large else 600_000_000
    width = 2 if device.type == "mps" or torch.cuda.is_bf16_supported() else 4
    if shutil.disk_usage(path).free < size * width * 2:
        raise ValueError("Insufficient disk space for base and candidate weights")
    if device.type == "mps":
        budget = torch.mps.recommended_max_memory()
        if large and budget < 20 * 1024**3:
            raise ValueError(
                "1.7B full SFT exceeded this MPS memory budget in testing. Select local Quick (0.6B) or a larger GPU."
            )
    if recipe.data.split.validation:
        image_id()
    emit(path, "preflight", device=str(device), hardware=describe(device, torch))
