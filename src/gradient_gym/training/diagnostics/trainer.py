"""Bridge the locked Transformers optimizer sequence without a training loop."""

from typing import Any

from transformers import TrainerCallback
from trl import SFTTrainer

from gradient_gym.artifacts import ExperimentWriter

from ..base import RunContext
from .monitor import GradientMonitor


class DiagnosticTrainer(SFTTrainer):
    """Intercept only the verified pre-clipping method."""

    monitor: GradientMonitor

    def _clip_grad_norm(self, model: Any) -> Any:
        self.monitor.capture_pre_clip(model, self.state)
        return super()._clip_grad_norm(model)


class GradientCallback(TrainerCallback):
    """Join the unclipped path and check the accelerator after each step."""

    def __init__(self, trainer: DiagnosticTrainer) -> None:
        """Share the trainer monitor."""
        self.trainer = trainer

    def on_pre_optimizer_step(
        self, args: Any, state: Any, control: Any, **kw: Any
    ) -> None:
        """Observe when no clipping hook fired."""
        if args.max_grad_norm <= 0:
            self.trainer.monitor.capture_pre_clip(kw["model"], state)

    def on_step_end(self, args: Any, state: Any, control: Any, **kw: Any) -> None:
        """Check actual progress before publication."""
        self.trainer.monitor.commit(
            state.global_step, self.trainer.accelerator.optimizer_step_was_skipped
        )


def attach(trainer: DiagnosticTrainer, context: RunContext) -> None:
    """Reject sharding and scaled gradients before allocating observation buffers."""
    if (
        trainer.model is None
        or trainer.accelerator.num_processes != 1
        or trainer.accelerator.scaler is not None
        or len({p.device for p in trainer.model.parameters()}) != 1
    ):
        raise ValueError("Module diagnostics require one unscaled device")
    trainer.monitor = GradientMonitor(
        ExperimentWriter.attach(context.path), context.recipe.training.diagnostics
    )
    trainer.add_callback(GradientCallback(trainer))
