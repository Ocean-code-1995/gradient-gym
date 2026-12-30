import pytest

from gradient_gym.selection.verification import (
    freeze,
    probes,
    sample_indices,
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


@pytest.mark.parametrize(
    "size", [0, 1, 2, 511, 512, 513, 2**24 + 2, 151936 * 1024, 2**55]
)
def test_exact_sample_indices(size: int) -> None:
    indices = sample_indices(size)
    assert len(indices) == min(512, size)
    assert indices == sorted(set(indices))
    if size:
        assert indices[0] == 0
        assert indices[-1] == size - 1
        assert all(0 <= index < size for index in indices)
    if size > 512:
        gaps = [b - a for a, b in zip(indices, indices[1:], strict=False)]
        assert max(gaps) - min(gaps) <= 1


def test_qwen_embedding_probe_without_allocating_weights() -> None:
    """Exercise real indexing over a zero-stride view of the failed tensor shape."""
    torch = pytest.importorskip("torch")
    model = torch.nn.Module()
    model.embedding = torch.nn.Parameter(
        torch.ones(1).expand(151936, 1024), requires_grad=False
    )
    model.active = torch.nn.Parameter(torch.ones(1))
    model.active.grad = torch.ones(1)
    indices, values = probes(model)["embedding"]
    assert indices.dtype == torch.long and indices.device == model.embedding.device
    assert indices[-1].item() == 155582463
    assert values.numel() == 512 and values.eq(1).all()
