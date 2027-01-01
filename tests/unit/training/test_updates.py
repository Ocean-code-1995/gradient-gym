"""Check opt-in matched-coordinate measurements and descriptive correlation."""

from typing import Any

import pytest
import torch

from gradient_gym.config.models.diagnostics import DiagnosticsConfig
from gradient_gym.pipeline.optimization import spearman
from gradient_gym.training.diagnostics.updates import measure, snapshot


@pytest.mark.parametrize(
    "keys", [["update_rms"], ["relative_change"], ["update_rms", "relative_change"]]
)
def test_updates(keys: list[str]) -> None:
    policy = DiagnosticsConfig(mode="custom", measurements=keys)
    model = torch.nn.Linear(2, 1, bias=False)
    rows: list[dict[str, Any]] = [{"name": "weight", "status": "measured"}]
    with torch.no_grad():
        model.weight.copy_(torch.tensor([[3.0, 4.0]]))
        samples = snapshot(model, rows, policy)
        model.weight[0, 1] += 1
        measure(samples, policy)
        assert set(rows[0]) & {"update_rms", "relative_change"} == set(keys)
        for k in keys:
            assert rows[0][k] == pytest.approx(
                0.2 if k == "relative_change" else 0.5**0.5
            )
        model.weight.zero_()
        row: dict[str, Any] = {"name": "weight", "status": "measured"}
        measure(snapshot(model, [row], policy), policy)
        assert "relative_change" not in row
        assert ("zero_denominator" in row) == ("relative_change" in keys)


def test_ranks() -> None:
    assert spearman([1, 2, 2], [3, 1, 1]) == pytest.approx(-1)
    assert spearman([1, 1, 1], [1, 2, 3]) is None
    assert spearman([1, 2], [1, 2]) is None
    assert not DiagnosticsConfig(mode="research").observe_updates
    assert DiagnosticsConfig(mode="research", updates=True).observe_updates
