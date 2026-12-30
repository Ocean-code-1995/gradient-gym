"""Attach ordinary PEFT adapters only after matching the loaded base."""

from typing import Any

from gradient_gym.artifacts.storage import Row
from gradient_gym.config.models.lora import LoRA
from gradient_gym.model_analysis.spectrum import PROJECTION
from gradient_gym.selection.lora import resolve


def inject(model: Any, policy: LoRA, name: str, revision: str) -> tuple[Any, Row]:
    """Validate the loaded inventory and verify exact adapter shapes before training."""
    from peft import LoraConfig, PeftModel, get_peft_model
    from torch.nn import Linear

    if isinstance(model, PeftModel):
        raise ValueError("Cannot stack LoRA adapters")
    rows = []
    for path, p in model.named_parameters():
        match = PROJECTION.fullmatch(path)
        rows.append(
            {
                "name": path,
                "count": p.numel(),
                "shape": list(p.shape),
                "block": int(match[1]) if match else None,
                "family": (match[2] or match[3]) if match else None,
            }
        )
    report = resolve(name, revision, rows, policy)
    expected = {}
    for target, (m, n) in report["shapes"].items():
        if not isinstance(model.get_submodule(target), Linear):
            raise ValueError("LoRA requires linear projections")
        for factor, shape in [("A", (policy.rank, n)), ("B", (m, policy.rank))]:
            expected[f"base_model.model.{target}.lora_{factor}.default.weight"] = shape
    config = LoraConfig(
        task_type="CAUSAL_LM",
        target_modules=list(report["shapes"]),
        r=policy.rank,
        lora_alpha=policy.alpha,
        lora_dropout=policy.dropout,
        bias="none",
        revision=revision,
    )
    wrapped = get_peft_model(model, config)
    wrapped.peft_config["default"].base_model_name_or_path = name
    actual = {
        k: tuple(p.shape) for k, p in wrapped.named_parameters() if p.requires_grad
    }
    if actual != expected:
        raise ValueError("PEFT trainable tensors differ from reviewed LoRA targets")
    report.pop("modules")
    return wrapped, report
