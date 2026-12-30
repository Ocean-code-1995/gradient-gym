"""Regression examples for reference-first candidate comparisons."""

from pathlib import Path

import pytest

from gradient_gym.artifacts.storage import Row, digest
from gradient_gym.pipeline.contrasts import contrasts, direct


def test_direct() -> None:
    protocol: Row = {"ids": [1, 2], "attempts": 1, "profile": "development"}
    reference: list[Row] = [
        {
            "role": "sft",
            "task_id": i,
            "attempt": 0,
            "passed": 1,
            "total": 2,
            "protocol": digest(protocol),
        }
        for i in [1, 2]
    ]
    candidate = [reference[0], {**reference[1], "passed": 2}]
    result = direct(reference, candidate, protocol)
    assert result["gain_pp"] == 25 and result["tied"] == 1
    assert result["interval_pp"] == [0, 50]
    assert direct(candidate, reference, protocol)["interval_pp"] == [-50, 0]
    assert direct(candidate, candidate, protocol)["tied"] == 2
    for invalid in (
        candidate[:1],
        candidate * 2,
        [{**candidate[0], "protocol": "different"}, candidate[1]],
    ):
        with pytest.raises(ValueError):
            direct(reference, invalid, protocol)
    with pytest.raises(ValueError):
        contrasts(Path("."), ["same", "same"])


def test_lora_counts_use_matching_adapter_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from gradient_gym.pipeline.contrasts import _metrics

    recipe = {
        "model": {},
        "training": {
            "selection": {"strategy": "lora", "rank": 8, "fingerprint": "a"},
            "method": "sft",
            "loss": {},
        },
        "data": {},
    }
    adapter: Row = {
        "fingerprint": "a",
        "trainable": 128,
        "adapter_bytes": 500000,
        "merged_weight_bytes": 4000000,
        "export_seconds": 2,
    }
    row = {
        "recipe": recipe,
        "training": {"parameters": 1000000},
        "adapter": adapter,
        "events": [],
        "profile": "quick",
        "id": "run",
    }
    monkeypatch.setattr("gradient_gym.pipeline.contrasts.details", lambda path: row)
    result = _metrics(tmp_path)
    assert result["strategy"] == "LoRA r8"
    metrics = result["metrics"]
    assert metrics["parameters"] == 128 and metrics["adapter_mb"] == 0.5
    assert metrics["merged_mb"] == 4 and metrics["export_seconds"] == 2
    adapter["fingerprint"] = "stale"
    assert _metrics(tmp_path)["metrics"]["parameters"] is None
