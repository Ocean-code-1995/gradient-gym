"""Exercise CPU optimizer parity, deduplication and sealed telemetry."""

from pathlib import Path
from types import SimpleNamespace

import pytest
import torch

from gradient_gym.artifacts import ExperimentReader, ExperimentWriter
from gradient_gym.config.models.diagnostics import DiagnosticsConfig
from gradient_gym.training.diagnostics.monitor import GradientMonitor


@pytest.mark.parametrize("bound", [0, 1])
def test_observations(tmp_path: Path, bound: int) -> None:
    writer = ExperimentWriter("observed", root_dir=tmp_path)
    policy = DiagnosticsConfig(mode="detailed")
    monitor = GradientMonitor(writer, policy)
    model = torch.nn.Linear(4, 1)
    model.bias.requires_grad_(False)
    model.tied = model.weight
    expected = model.weight.detach().clone()
    optimizer = torch.optim.SGD(model.parameters(), lr=0.1)
    for step in range(3):
        g = torch.tensor([[0.0, -3.0, 4.0, 0.0]])
        model.weight.grad = g.clone()
        monitor.capture_pre_clip(model, SimpleNamespace(global_step=step, max_steps=3))
        if bound:
            torch.nn.utils.clip_grad_norm_(model.parameters(), bound)
        optimizer.step()
        expected.add_(g * (min(1, bound / (5 + 1e-6)) if bound else 1), alpha=-0.1)
        monitor.commit(step + 1, False)
    monitor.close()
    torch.testing.assert_close(model.weight, expected)
    writer.finish("succeeded")
    frames = ExperimentReader(tmp_path).optimization(writer.run_id)["frames"]
    assert [f["step"] for f in frames] == [0, 1, 3]
    weight, bias = frames[1]["rows"]
    assert bias["status"] == "frozen"
    assert [weight[k] for k in ("rms", "maximum", "zeros", "contribution")] == [
        2.5,
        4,
        0.5,
        25,
    ]


def test_cadence() -> None:
    policy = DiagnosticsConfig(mode="detailed")
    for n in (1, 10, 23, 140):
        assert policy.preview(n)["captures"] == sum(
            policy.scheduled(i, n) for i in range(1, n + 1)
        )
    with pytest.raises(ValueError):
        DiagnosticsConfig(
            mode="custom", measurements=["contribution"], scope=["q_proj"]
        )
