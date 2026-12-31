"""Verify collection at the event boundary without a model or provider."""

from pathlib import Path
from types import SimpleNamespace

import pytest

from gradient_gym.config.models.diagnostics import DiagnosticsConfig
from gradient_gym.training.sft import callback


@pytest.mark.parametrize(
    "mode,keys",
    [
        ("off", set()),
        ("standard", {"grad_norm", "learning_rate", "clip_limit", "above_limit"}),
        ("custom", {"clip_limit", "above_limit"}),
    ],
)
def test_filter(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str, keys: set[str]
) -> None:
    recorded = {}

    def save(path: Path, stage: str, **fields: float) -> None:
        recorded.update(fields)

    monkeypatch.setattr("gradient_gym.training.sft.emit", save)
    policy = DiagnosticsConfig(
        mode=mode, measurements=["clipping"] if mode == "custom" else []
    )
    callback(tmp_path, policy).on_log(
        SimpleNamespace(max_grad_norm=1),
        SimpleNamespace(global_step=1, max_steps=2),
        None,
        logs={"loss": 0, "learning_rate": 0, "grad_norm": 2},
    )
    assert recorded.keys() == keys | {"step", "total", "loss"}
    assert recorded.get("above_limit", 1) == 1


def test_empty_custom() -> None:
    with pytest.raises(ValueError):
        DiagnosticsConfig(mode="custom")
