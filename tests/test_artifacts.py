"""Regression tests for baseline reuse and immutable candidate identity."""

from pathlib import Path

import pytest

from gradient_gym.artifacts.storage import candidate_digest, digest
from gradient_gym.evaluation.baseline import valid_baseline
from gradient_gym.training.sft import check_parity


def test_baseline_cache_requires_all_protocol_keys() -> None:
    info = {"ids": [11], "attempts": 2, "seed": 0}
    rows = [
        {
            "task_id": 11,
            "attempt": i,
            "role": "base",
            "seed": 1111 + i,
            "protocol": digest(info),
            "passed": 2,
            "total": 4,
            "score": 0.5,
        }
        for i in range(2)
    ]
    assert valid_baseline(rows, info)
    for key in ("scoring_policy", "seed_policy"):
        assert not valid_baseline(rows, dict(info, **{key: "changed"}))
    assert not valid_baseline(rows, dict(info, seed=1))
    assert not valid_baseline(rows[:1], info)
    assert not valid_baseline(rows[:1] * 2, info)
    mismatches: list[dict[str, object]] = [
        {"score": 1},
        {"role": "sft"},
        {"seed": 0},
        {"total": 0},
    ]
    for mismatch in mismatches:
        assert not valid_baseline([rows[0], dict(rows[1], **mismatch)], info)


def test_candidate_changes(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="Missing"):
        candidate_digest(tmp_path)
    weights = tmp_path / "model.safetensors"
    weights.write_bytes(b"fixture")
    original = candidate_digest(tmp_path)
    weights.write_bytes(b"other")
    assert candidate_digest(tmp_path) != original


def test_reject_context_in_loss() -> None:
    expected = [{"task_id": 1, "input_ids": [1, 2], "labels": [-100, 2]}]
    with pytest.raises(ValueError, match="TRL labels"):
        check_parity([dict(expected[0], labels=[1, 2])], expected, None)


def test_protocol_tracks_nested_helpers(tmp_path: Path) -> None:
    from gradient_gym.evaluation.protocol import evaluator_digest

    nested = tmp_path / "policies"
    nested.mkdir()
    before = evaluator_digest(tmp_path)
    (nested / "seeds.py").write_text("version = 1")
    first = evaluator_digest(tmp_path)
    (nested / "seeds.py").write_text("version = 2")
    assert before != first != evaluator_digest(tmp_path)
