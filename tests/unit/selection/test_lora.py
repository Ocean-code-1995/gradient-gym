import pytest

from gradient_gym.config.models.lora import LoRA
from gradient_gym.selection.lora import resolve


def test_budget() -> None:
    rows = [
        {
            "name": f"model.layers.0.self_attn.{k}_proj.weight",
            "family": k + "_proj",
            "shape": [m, 1024],
            "count": m * 1024,
            "block": 0,
        }
        for k, m in [("q", 2048), ("v", 1024)]
    ]
    policy = LoRA.model_validate(
        {
            "strategy": "lora",
            "rank": 16,
            "alpha": 32,
            "dropout": 0.05,
            "targets": {"families": ["q_proj", "v_proj"]},
        }
    )
    report = resolve("q", "a" * 40, rows, policy)
    assert report["trainable"] == 81920
    policy.fingerprint = report["fingerprint"]
    assert (
        resolve("q", "a" * 40, rows[::-1], policy)["fingerprint"] == policy.fingerprint
    )
    with pytest.raises(ValueError, match="changed"):
        resolve("q", "b" * 40, rows, policy)
    policy.rank = 1025
    with pytest.raises(ValueError, match="rank"):
        resolve("q", "a" * 40, rows, policy)
