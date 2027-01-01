"""Verify stable sampling and count conservation without model downloads."""

import torch

from gradient_gym.config.models.diagnostics import DiagnosticsConfig
from gradient_gym.training.diagnostics.distributions import coordinates, distribution


def test_sample() -> None:
    policy = DiagnosticsConfig(mode="research")
    x = torch.empty((128, 64)).T
    state = torch.random.get_rng_state()
    ids = coordinates("q_proj", x, policy)
    assert len(ids.unique()) == 4096
    assert torch.equal(ids, coordinates("q_proj", x, policy))
    assert torch.equal(state, torch.random.get_rng_state())


def test_tails() -> None:
    x = torch.tensor([-1.0, 0.0, 1.0])
    h = distribution(x, ("histogram",))
    assert list(h) == ["histogram"]
    assert h["histogram"].sum() == 3
    assert h["histogram"][[0, -2, -1]].tolist() == [1, 1, 1]
    q = distribution(x, ("percentiles",))
    assert list(q) == ["percentiles"]
    torch.testing.assert_close(q["percentiles"], torch.tensor([-0.9, 0.0, 0.9, 1.0]))
