"""Publish reusable adapter weights separately from a verified standalone model."""

from pathlib import Path
from typing import Any

from gradient_gym.artifacts.events.lifecycle import phase
from gradient_gym.artifacts.manifest import fingerprint
from gradient_gym.artifacts.storage import Row, read, save


def logits(model: Any) -> Any:
    """Measure a deterministic nonprivate comparison input."""
    import torch

    with torch.inference_mode():
        return (
            model.eval()(
                torch.tensor([[1, 2, 3]], device=model.device), use_cache=False
            )
            .logits.float()
            .cpu()
        )


def verify(model: Any, reference: Any) -> None:
    """Bound absolute and relative drift after low-precision merge."""
    import torch

    tolerance = (
        0.25
        if model.dtype == torch.bfloat16
        else 0.04
        if model.dtype == torch.float16
        else 0.0002
    )
    torch.testing.assert_close(logits(model), reference, atol=tolerance, rtol=tolerance)


def export(path: Path, model: Any, temp: Path, report: Row) -> Any:
    """Round-trip the adapter on its frozen base before creating standalone weights."""
    from time import monotonic

    import peft
    from peft import PeftModel
    from transformers import AutoModelForCausalLM

    start = monotonic()
    target = path / "adapter.partial"
    expected = logits(model)
    with phase(path, "adapter_save", "artifacts"):
        model.save_pretrained(
            target, safe_serialization=True, save_embedding_layers=False
        )
        (target / "README.md").unlink(missing_ok=True)
        cfg = read(target / "adapter_config.json")
        if (
            cfg["base_model_name_or_path"] != report["model"]
            or cfg["revision"] != report["revision"]
        ):
            raise ValueError("Adapter base metadata mismatch")
        hashes = {p.name: fingerprint(p) for p in target.iterdir()}
        if set(hashes) != {"adapter_config.json", "adapter_model.safetensors"}:
            raise ValueError("Unexpected adapter files")
        target = target.rename(path / "adapter")
    with phase(path, "adapter_reload", "artifacts"):
        base = model.unload()
        restored = PeftModel.from_pretrained(base, str(target), local_files_only=True)
        verify(restored, expected)
    with phase(path, "adapter_merge", "artifacts"):
        merged = restored.merge_and_unload(safe_merge=True)
        verify(merged, expected)
        merged.save_pretrained(temp, safe_serialization=True)
        if (temp / "adapter_config.json").exists():
            raise ValueError("Standalone export contains adapter metadata")
        reloaded = AutoModelForCausalLM.from_pretrained(
            temp, local_files_only=True, dtype=merged.dtype, use_safetensors=True
        )
        verify(reloaded, expected)
    report.update(
        files=hashes,
        adapter_bytes=sum(p.stat().st_size for p in target.iterdir()),
        merged_weight_bytes=sum(p.stat().st_size for p in temp.glob("*.safetensors")),
        export_seconds=monotonic() - start,
        peft=peft.__version__,
    )
    save(path / "training/adapter.json", report)
    return merged
