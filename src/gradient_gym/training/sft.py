"""Train all model weights with TRL on prepared assistant targets.

The method verifies native tokenization before optimization and saves a
candidate for a separate evaluation worker. Validation loss measures token
prediction, not the fraction of MBPP tests passed.
"""

from __future__ import annotations

import math
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any

from gradient_gym.artifacts.events.lifecycle import phase
from gradient_gym.artifacts.layout import file
from gradient_gym.artifacts.storage import Row, candidate_digest, emit, save
from gradient_gym.config.models.diagnostics import DiagnosticsConfig
from gradient_gym.data.prepared import verified
from gradient_gym.execution.cancellation import check_cancel
from gradient_gym.execution.diagnostics import check_placement
from gradient_gym.models.loading import load_model

from .base import RunContext, TrainingMethod, TrainingResult

if TYPE_CHECKING:
    from trl import SFTConfig, SFTTrainer


def check_parity(native: Any, expected: list[Row], collator: Any) -> None:
    """Compare every native example with its prepared reference in row order.

    Args:
        native: Trainer dataset for one nonempty partition.
        expected: Per-trace token IDs and labels before batch padding.
        collator: Native batch builder used to check the first and last rows.

    Raises:
        ValueError: If counts, IDs or labels differ, or any sampled padding
            position contributes to the loss.
    """
    if native is None or not expected or len(native) != len(expected):
        raise ValueError("TRL dropped training examples")
    for i, row in enumerate(native):
        for field in ("input_ids", "labels"):
            if row[field] != expected[i][field]:
                raise ValueError(f"TRL {field} mismatch: task {expected[i]['task_id']}")
    batch = collator([native[0], native[-1]])
    if (batch["labels"][batch["attention_mask"] == 0] != -100).any():
        raise ValueError("Padding leaked into loss")


def callback(path: Path, policy: DiagnosticsConfig | None = None) -> Any:
    """Build a callback for cancellation and sparse training events.

    Training and validation losses may arrive separately at one optimizer
    step. Omitted measurements stay absent; nonfinite values fail the run.
    """
    from transformers import TrainerCallback

    enabled = (policy or DiagnosticsConfig()).enabled

    class Metrics(TrainerCallback):
        restore: Any = None

        def on_train_begin(
            self, args: Any, state: Any, control: Any, **kw: Any
        ) -> None:
            if args.eval_on_start:
                import random

                import numpy as np
                import torch

                model = kw["model"]
                device = model.device.type
                backend = getattr(torch, device) if device in ("cuda", "mps") else None
                py, numpy, cpu = (
                    random.getstate(),
                    np.random.get_state(),
                    torch.get_rng_state(),
                )
                accelerator = backend.get_rng_state() if backend else None
                mode = model.training

                def restore() -> None:
                    model.train(mode)
                    random.setstate(py)
                    np.random.set_state(numpy)
                    torch.set_rng_state(cpu)
                    if backend:
                        backend.set_rng_state(accelerator)

                self.restore = restore

        def on_step_begin(self, args: Any, state: Any, control: Any, **kw: Any) -> None:
            check_cancel(path)

        validation_start: float | None = None

        def on_prediction_step(
            self, args: Any, state: Any, control: Any, **kw: Any
        ) -> None:
            if self.validation_start is None:
                self.validation_start = time.monotonic()
                emit(
                    path,
                    "training",
                    kind="validation_first_batch",
                    category="validation",
                    severity="info",
                )

        def on_evaluate(self, args: Any, state: Any, control: Any, **kw: Any) -> None:
            if self.restore is not None:
                self.restore()
                self.restore = None
            if self.validation_start is not None:
                emit(
                    path,
                    "training",
                    kind="validation_completed",
                    category="validation",
                    severity="info",
                    duration_s=time.monotonic() - self.validation_start,
                )
                self.validation_start = None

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
            if (
                state.global_step == 0
                and "eval_loss" in point
                and "eval_runtime" in logs
            ):
                point["duration_s"] = float(logs["eval_runtime"])
            if not all(map(math.isfinite, point.values())):
                raise ValueError("Nonfinite training metric")
            norm = point.get("grad_norm")
            for field in ("learning_rate", "grad_norm"):
                if field not in enabled:
                    point.pop(field, None)
                    if logs:
                        logs.pop(field, None)
            if logs:
                for alias in ("lr", "gradient_norm"):
                    logs.pop(alias, None)
            if "clipping" in enabled:
                bound = getattr(args, "max_grad_norm", None)
                if (
                    bound is not None
                    and math.isfinite(bound)
                    and (norm is not None or (bound <= 0 and "loss" in point))
                ):
                    point["clip_limit"] = float(bound)
                    if bound > 0 and norm is not None:
                        point["above_limit"] = float(norm > bound)
            emit(
                path, "training", step=state.global_step, total=state.max_steps, **point
            )

    return Metrics()


class SupervisedFineTuning(TrainingMethod):
    """Fine-tune the base model on assistant tokens using native TRL NLL.

    Use the same prepared examples for reference checks and trainer inputs.
    Validation runs only when a validation partition exists. The saved model
    is the final candidate, not the checkpoint with the lowest loss.
    """

    def _configure_sft(self, context: RunContext, *, has_validation: bool) -> SFTConfig:
        """Translate effective limits into TRL settings without allocating weights.

        Disable step evaluation when there is no validation partition.
        """
        from trl import SFTConfig

        recipe = context.recipe
        profile = context.profile
        t = recipe.training
        return SFTConfig(
            output_dir=str(context.path / "work"),
            assistant_only_loss=True,
            loss_type="nll",
            max_length=t.max_length,
            num_train_epochs=t.epochs,
            max_steps=profile.max_steps or -1,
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
            eval_on_start=has_validation and profile.baseline,
            eval_strategy="steps" if has_validation and profile.eval_steps else "no",
            eval_steps=profile.eval_steps if has_validation else None,
            bf16=False,
            fp16=False,
            gradient_checkpointing=True,
            gradient_checkpointing_kwargs={"use_reentrant": False},
            optim=t.optimizer,
            dataloader_pin_memory=False,
            prediction_loss_only=True,
            disable_tqdm=True,
        )

    def _initialize_sft_trainer(
        self, context: RunContext, model: Any, tokenizer: Any, data: Row
    ) -> SFTTrainer:
        """Bind prepared conversations and verify TRL labels before optimization."""
        from datasets import Dataset
        from trl import SFTTrainer

        valid = bool(data["raw"]["validation"])
        args = self._configure_sft(context, has_validation=valid)
        factory: Any = SFTTrainer
        if context.recipe.training.diagnostics.modules:
            from .diagnostics.trainer import DiagnosticTrainer

            factory = DiagnosticTrainer
        trainer = factory(
            model=model,
            processing_class=tokenizer,
            args=args,
            callbacks=[callback(context.path, context.recipe.training.diagnostics)],
            train_dataset=Dataset.from_list(data["raw"]["train"]),
            eval_dataset=Dataset.from_list(data["raw"]["validation"])
            if valid
            else None,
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

    def train(self, context: RunContext) -> TrainingResult:
        """Train and save a candidate after checking placement and supervision.

        Probe the longest training example before optimization. After training,
        check selected and frozen weight samples for changes; this is not
        a claim that every parameter changed or that task performance improved.

        Args:
            context: Resolved run, placement policy and effective schedule.

        Returns:
            Candidate and performance paths. Training seconds include any final
            validation pass but exclude the preflight batch and checkpoint save.

        Raises:
            ValueError: If prepared inputs, label parity, memory headroom or
                numerical update checks fail.
            InterruptedError: If cancellation is detected before saving.
        """
        import torch
        from transformers import set_seed

        path, recipe = context.path, context.recipe
        set_seed(recipe.experiment.seed)
        data = verified(path)
        model, tok = load_model(
            recipe, path, "training", worker_cuda=context.worker_cuda
        )
        model.config.use_cache = False
        from gradient_gym.selection.verification import (
            freeze,
            verify_optimizer,
            verify_updates,
        )

        selection = recipe.training.selection.model_dump()
        with phase(path, "selection_application"):
            adapter = None
            if recipe.training.selection.strategy == "lora":
                from .lora import inject

                model, adapter = inject(
                    model,
                    recipe.training.selection,
                    recipe.model.name,
                    recipe.model.revision,
                )
            else:
                freeze(model, selection)
        if model.device.type == "mps" and recipe.training.optimizer == "adamw_torch":
            # Adam allocates two additional dense moment tensors after backward.
            footprint = sum(p.numel() * p.element_size() for p in model.parameters())
            active = sum(
                p.numel() * p.element_size()
                for p in model.parameters()
                if p.requires_grad
            )
            if footprint + active * 3 > torch.mps.recommended_max_memory() * 0.75:
                raise ValueError(
                    "Full AdamW state plus gradients leaves insufficient MPS headroom. Review mbpp-local-quick.yaml (Adafactor) or use a larger GPU."
                )
        with phase(path, "trainer_initialization", "setup"):
            trainer = self._initialize_sft_trainer(context, model, tok, data)
        with phase(path, "gradient_preflight"):
            before = _probe_batch(context, model, trainer, data["partitions"]["train"])
        with phase(path, "optimizer_verification"):
            trainer.create_optimizer()
            verify_optimizer(model, trainer.optimizer)
        start = time.monotonic()
        with phase(path, "optimization", "training"):
            if context.recipe.training.diagnostics.modules:
                from .diagnostics.trainer import DiagnosticTrainer, attach

                assert isinstance(trainer, DiagnosticTrainer)
                attach(trainer, context)
                try:
                    output = trainer.train()
                finally:
                    trainer.monitor.close()
            else:
                output = trainer.train()
        if trainer.eval_dataset is not None and not any(
            "eval_loss" in item and item.get("step") == output.global_step
            for item in trainer.state.log_history
        ):
            trainer.evaluate()
        if not output.global_step:
            raise ValueError("No steps")
        with phase(path, "update_verification", "training"):
            evidence = verify_updates(model, before)
        if adapter:
            evidence["adapter"] = adapter
        _record_parameters(
            path, model, {**evidence, "selection_id": selection.get("id")}
        )
        train_seconds = time.monotonic() - start
        check_cancel(path)
        with phase(path, "serialization", "artifacts"):
            return _save_outputs(
                path, model, tok, output, train_seconds, start, adapter
            )


def _probe_batch(
    context: RunContext, model: Any, trainer: SFTTrainer, prepared: list[Row]
) -> Row:
    """Exercise the longest batch without stepping the optimizer."""
    import torch

    check_placement(model, model.device)
    model.gradient_checkpointing_enable(
        gradient_checkpointing_kwargs={"use_reentrant": False}
    )
    dataset = trainer.train_dataset
    if dataset is None or not hasattr(dataset, "__getitem__"):
        raise ValueError("SFT needs a finite, indexed training dataset")
    # Parity established identical order and token IDs. Fetch just one native row.
    index = max(range(len(prepared)), key=lambda i: len(prepared[i]["input_ids"]))
    longest = dataset[index]
    batch = trainer.data_collator([longest] * context.recipe.training.batch.per_device)
    loss = trainer.compute_loss(
        model, {k: v.to(model.device) for k, v in batch.items()}
    )
    loss.backward()
    if not torch.isfinite(loss) or not all(
        torch.isfinite(p.grad).all() for p in model.parameters() if p.grad is not None
    ):
        raise ValueError("Nonfinite preflight loss or gradient")
    from gradient_gym.selection.verification import probes

    with phase(context.path, "weight_sampling"):
        before = probes(model)
    model.zero_grad(set_to_none=True)
    del loss, batch
    if model.device.type == "mps":
        torch.mps.empty_cache()
    emit(
        context.path,
        "training",
        detail="Native label parity and longest batch verified",
    )

    return before


def _record_parameters(path: Path, model: Any, evidence: Row) -> None:
    import torch

    save(
        path / "training/parameters.json",
        {
            **evidence,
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


def _save_outputs(
    path: Path,
    model: Any,
    tokenizer: Any,
    output: Any,
    train_seconds: float,
    start: float,
    adapter: Row | None = None,
) -> TrainingResult:
    """Publish safe weights and performance metadata in the existing layout."""
    import torch

    result = TrainingResult(file(path, "candidate"), file(path, "training.json"))
    model.config.use_cache = True
    temp = path / "candidate.partial"
    if adapter:
        from .lora_export import export

        model = export(path, model, temp, adapter)
    else:
        model.save_pretrained(temp, safe_serialization=True)
    tokenizer.save_pretrained(temp)
    identity = candidate_digest(temp)
    result.model_dir.parent.mkdir(parents=True, exist_ok=True)
    temp.rename(result.model_dir)
    save(
        result.performance_path,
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
    return result
