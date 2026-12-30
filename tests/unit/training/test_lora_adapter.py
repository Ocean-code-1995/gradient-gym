from pathlib import Path

import pytest

from gradient_gym.config.models.lora import LoRA
from gradient_gym.selection.verification import probes, verify_optimizer, verify_updates
from gradient_gym.training.lora import inject


def test_tiny_adapter(tmp_path: Path) -> None:
    import torch
    from transformers import Qwen3Config, Qwen3ForCausalLM

    torch.manual_seed(42)
    model = Qwen3ForCausalLM(
        Qwen3Config(
            hidden_size=16,
            intermediate_size=32,
            num_hidden_layers=2,
            num_attention_heads=2,
            num_key_value_heads=1,
            head_dim=8,
            vocab_size=32,
            tie_word_embeddings=True,
        )
    )
    model.eval()
    ids = torch.tensor([[1, 2, 3, 4]])
    initial = model(ids).logits.detach()
    frozen = [(p, p.detach().clone()) for p in model.parameters()]
    policy = LoRA.model_validate(
        {
            "strategy": "lora",
            "rank": 4,
            "alpha": 8,
            "dropout": 0.0,
            "targets": {"families": ["q_proj", "v_proj"], "blocks": [1]},
        }
    )
    wrapped, report = inject(model, policy, "tiny", "a" * 40)
    assert report["trainable"] == 224
    with pytest.raises(ValueError, match="stack"):
        inject(wrapped, policy, "tiny", "a" * 40)
    torch.testing.assert_close(wrapped.eval()(ids).logits, initial)
    wrapped.train()
    wrapped.gradient_checkpointing_enable(
        gradient_checkpointing_kwargs={"use_reentrant": False}
    )
    optimizer = torch.optim.AdamW(
        [p for p in wrapped.parameters() if p.requires_grad], lr=0.01
    )
    verify_optimizer(wrapped, optimizer)
    wrapped(ids, labels=ids, use_cache=False).loss.backward()
    before = probes(wrapped)
    optimizer.step()
    assert verify_updates(wrapped, before)["changed_samples"]
    assert all(torch.equal(p, v) for p, v in frozen)
    assert not torch.equal(wrapped.eval()(ids).logits, initial)
    from gradient_gym.training.lora_export import export

    names = [n for n, p in wrapped.named_parameters() if p.requires_grad]
    export(tmp_path, wrapped, tmp_path / "final", report)
    assert (tmp_path / "adapter/adapter_model.safetensors").exists()
    assert not (tmp_path / "final/adapter_config.json").exists()
    from unittest.mock import Mock

    from gradient_gym.pipeline.adapter_files import check_adapter, verify_private

    api = Mock()
    from gradient_gym.artifacts.storage import Row

    plan: Row = {
        "recipe": {"training": {"selection": {"fingerprint": report["fingerprint"]}}},
        "repo": "example/tiny",
        "revision": "b" * 40,
        "files": {"tokenizer.json": "", "model.safetensors": "", "config.json": ""},
    }
    metadata = {
        "training/adapter.json": report,
        "training/parameters.json": {
            "trainable_count": 224,
            "trainable": names,
            "changed_samples": 1,
            "frozen_checked": 1,
        },
    }
    check_adapter(plan, metadata)
    weights = Mock(sha256=report["files"]["adapter_model.safetensors"])
    api.repository.files.return_value = {
        **plan["files"],
        "adapter/adapter_config.json": Mock(),
        "adapter/adapter_model.safetensors": weights,
    }
    api.repository.download.return_value = tmp_path / "adapter/adapter_config.json"
    verify_private(api, plan, report)
    weights.sha256 = "0" * 64
    with pytest.raises(ValueError, match="weights changed"):
        verify_private(api, plan, report)
