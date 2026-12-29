import pytest

from gradient_gym.selection.verification import (
    freeze,
    probes,
    verify_optimizer,
    verify_updates,
)


def test_late_layer_only() -> None:
    torch = pytest.importorskip("torch")
    from torch.utils.checkpoint import checkpoint

    model = torch.nn.Sequential(torch.nn.Linear(2, 2), torch.nn.Linear(2, 2))
    freeze(
        model,
        {
            "strategy": "saved",
            "names": ["1.weight"],
            "shapes": {"1.weight": [2, 2]},
            "total": 12,
            "trainable": 4,
        },
    )
    optimizer = torch.optim.SGD([model[1].weight], lr=0.1)
    verify_optimizer(model, optimizer)
    checkpoint(model, torch.ones(1, 2), use_reentrant=False).sum().backward()
    before = probes(model)
    with pytest.raises(ValueError, match="No finite"):
        verify_updates(model, before)
    optimizer.step()
    assert verify_updates(model, before)["changed_samples"] == ["1.weight"]
    with torch.no_grad():
        model[0].weight.add_(1)
    with pytest.raises(ValueError, match="Frozen"):
        verify_updates(model, before)
