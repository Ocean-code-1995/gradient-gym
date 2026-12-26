"""Native pinned TRL SFT, with exact preflight label parity."""

import math
import time
from pathlib import Path
from typing import Any

from gradient_gym.artifacts.layout import (
    file,
)
from gradient_gym.artifacts.storage import Row, candidate_digest, emit, read, save
from gradient_gym.config.models.recipe import Recipe
from gradient_gym.execution.hardware import check_placement
from gradient_gym.models.loading import load_model
from gradient_gym.pipeline.control import check_cancel
from gradient_gym.pipeline.preparation import verified


def check_parity(native: Any, expected: list[Row], collator: Any) -> None:
    """Verify every native row and verify padding in mixed-length batches."""
    if len(native) != len(expected):
        raise ValueError("TRL dropped training examples")
    for i, row in enumerate(native):
        for field in ("input_ids", "labels"):
            if row[field] != expected[i][field]:
                raise ValueError(f"TRL {field} mismatch: task {expected[i]['task_id']}")
    batch = collator([native[0], native[-1]])
    if (batch["labels"][batch["attention_mask"] == 0] != -100).any():
        raise ValueError("Padding leaked into loss")


def callback(path: Path) -> Any:
    """Emit sparse measured points, preserving distinct event identities."""
    from transformers import TrainerCallback

    class Metrics(TrainerCallback):
        def on_step_begin(self, args: Any, state: Any, control: Any, **kw: Any) -> None:
            check_cancel(path)

        def on_log(
            self, args: Any, state: Any, control: Any, logs: Any = None, **kw: Any
        ) -> None:
            keys = (
                "loss",
                "eval_loss",
                "learning_rate",
                "grad_norm",
                "epoch",
                "train_samples_per_second",
            )
            point = {k: float(v) for k, v in (logs or {}).items() if k in keys}
            if not all(map(math.isfinite, point.values())):
                raise ValueError("Nonfinite training metric")
            emit(
                path, "training", step=state.global_step, total=state.max_steps, **point
            )

    return Metrics()


def trainer_for(
    path: Path, recipe: Recipe, quick: bool, model: Any, tok: Any, data: Row
) -> Any:
    """Use conversation inputs to cross-check the independent inspection path."""
    from datasets import Dataset
    from trl import SFTConfig, SFTTrainer

    t = recipe.training
    valid = bool(data["raw"]["validation"])
    args = SFTConfig(
        output_dir=str(path / "work"),
        assistant_only_loss=True,
        loss_type="nll",
        max_length=t.max_length,
        num_train_epochs=t.epochs,
        max_steps=10 if quick else -1,
        learning_rate=t.learning_rate,
        lr_scheduler_type=t.scheduler.type,
        warmup_steps=t.scheduler.warmup_ratio,
        per_device_train_batch_size=t.batch.per_device,
        per_device_eval_batch_size=1,
        gradient_accumulation_steps=t.batch.gradient_accumulation_steps,
        logging_steps=1,
        logging_nan_inf_filter=False,
        save_strategy="no",
        report_to="none",
        seed=recipe.experiment.seed,
        eval_strategy="steps" if valid and (quick or t.eval_steps) else "no",
        eval_steps=2 if quick else t.eval_steps,
        bf16=False,
        fp16=False,
        gradient_checkpointing=True,
        optim=t.optimizer,
        dataloader_pin_memory=False,
        prediction_loss_only=True,
        disable_tqdm=True,
    )
    trainer = SFTTrainer(
        model=model,
        processing_class=tok,
        args=args,
        callbacks=[callback(path)],
        train_dataset=Dataset.from_list(data["raw"]["train"]),
        eval_dataset=Dataset.from_list(data["raw"]["validation"]) if valid else None,
    )
    check_parity(
        trainer.train_dataset, data["partitions"]["train"], trainer.data_collator
    )
    if valid:
        check_parity(
            trainer.eval_dataset,
            data["partitions"]["validation"],
            trainer.data_collator,
        )
    return trainer


def train(path: Path, quick: bool, *, worker_cuda: bool = False) -> None:
    """Probe the longest batch without stepping, train, verify update and save."""
    import torch
    from transformers import set_seed

    recipe = Recipe.model_validate(read(file(path, "resolved.json")))
    set_seed(recipe.experiment.seed)
    data = verified(path)
    model, tok = load_model(recipe, path, "training", worker_cuda=worker_cuda)
    model.config.use_cache = False
    if model.device.type == "mps" and recipe.training.optimizer == "adamw_torch":
        # Adam allocates two additional dense moment tensors after backward.
        footprint = sum(p.numel() * p.element_size() for p in model.parameters())
        if footprint * 4 > torch.mps.recommended_max_memory() * 0.75:
            raise ValueError(
                "Full AdamW state plus gradients leaves insufficient MPS headroom. Review mbpp-local-quick.yaml (Adafactor) or use a larger GPU."
            )
    trainer = trainer_for(path, recipe, quick, model, tok, data)
    check_placement(model, model.device)
    model.gradient_checkpointing_enable(
        gradient_checkpointing_kwargs={"use_reentrant": False}
    )
    longest = max(trainer.train_dataset, key=lambda r: len(r["input_ids"]))
    batch = trainer.data_collator([longest] * recipe.training.batch.per_device)
    loss = trainer.compute_loss(
        model, {k: v.to(model.device) for k, v in batch.items()}
    )
    loss.backward()
    if not torch.isfinite(loss) or not all(
        torch.isfinite(p.grad).all() for p in model.parameters() if p.grad is not None
    ):
        raise ValueError("Nonfinite preflight loss or gradient")
    model.zero_grad(set_to_none=True)
    del loss, batch
    if model.device.type == "mps":
        torch.mps.empty_cache()
    emit(path, "training", detail="Native label parity and longest batch verified")
    probe = model.model.layers[0].self_attn.q_proj.weight
    save(
        path / "training/parameters.json",
        {
            "trainable": [n for n, p in model.named_parameters() if p.requires_grad],
            "trainable_count": sum(
                p.numel() for p in model.parameters() if p.requires_grad
            ),
            "frozen_count": sum(
                p.numel() for p in model.parameters() if not p.requires_grad
            ),
            "dtype": str(model.dtype),
            "cuda": torch.version.cuda,
        },
    )
    original = probe.detach().clone()
    start = time.monotonic()
    output = trainer.train()
    if trainer.eval_dataset is not None and not any(
        "eval_loss" in item and item.get("step") == output.global_step
        for item in trainer.state.log_history
    ):
        trainer.evaluate()
    if (
        not output.global_step
        or torch.equal(original, probe)
        or not torch.isfinite(probe).all()
    ):
        raise ValueError("No finite weight update verified")
    train_seconds = time.monotonic() - start
    check_cancel(path)
    model.config.use_cache = True
    temp = path / "candidate.partial"
    model.save_pretrained(temp, safe_serialization=True)
    tok.save_pretrained(temp)
    identity = candidate_digest(temp)
    file(path, "candidate").parent.mkdir(parents=True, exist_ok=True)
    temp.rename(file(path, "candidate"))
    save(
        file(path, "training.json"),
        {
            "candidate_digest": identity,
            "seconds": train_seconds,
            "save_seconds": time.monotonic() - start - train_seconds,
            "throughput_samples_per_second": output.metrics.get(
                "train_samples_per_second"
            ),
            "steps": output.global_step,
            "loss": output.training_loss,
            "weight_update": True,
            "parameters": sum(p.numel() for p in model.parameters()),
            "peak_bytes": torch.cuda.max_memory_allocated()
            if model.device.type == "cuda"
            else None,
        },
    )
