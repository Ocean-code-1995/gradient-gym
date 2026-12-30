"""Verify direction-independent model identity without network access."""

import pytest

from gradient_gym.pipeline.benchmark_models import (
    classify,
    model_label,
    public_identity,
)


def test_identity() -> None:
    base = public_identity("Qwen/Qwen3-0.6B@" + "a" * 40)
    candidate = {
        **base,
        "id": "run",
        "repository": "user/checkpoint",
        "revision": "b" * 40,
    }
    assert classify(base, candidate) == classify(candidate, base) == "matched"
    assert classify(base, public_identity("Qwen/Qwen3-1.7B")) == "exploratory"
    assert classify(candidate, public_identity("someone/unknown")) == "exploratory"
    with pytest.raises(ValueError):
        classify(base, base)
    for invalid in ["../bad", "/tmp/file", "user/model@main"]:
        with pytest.raises(ValueError):
            public_identity(invalid)
    assert (
        model_label(
            {
                "model": {"name": base["model"]},
                "training": {
                    "method": "sft",
                    "selection": {
                        "strategy": "saved",
                        "policy": {"strategy": "spectrum", "top_percent": 25},
                    },
                },
                "experiment": {"seed": 42},
            }
        )
        == "Qwen3-0.6B · SFT · Spectrum 25% · Seed 42"
    )
