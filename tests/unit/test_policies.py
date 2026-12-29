from pathlib import Path

import pytest

from gradient_gym.artifacts.storage import digest, save
from gradient_gym.selection.policies import Policy, resolve, stored


def test_policy_roundtrip(tmp_path: Path) -> None:
    identity = {"inventory": "test", "model": "qwen", "revision": "sha"}
    key = digest(identity)
    rows = [
        {
            "name": f"q{i}",
            "family": "q",
            "rank": i + 1,
            "block": i,
            "count": 4,
            "shape": [2, 2],
        }
        for i in range(28)
    ]
    save(
        tmp_path / "analyses" / f"{key}.json",
        {"id": key, "identity": identity, "modules": rows, "checksum": digest(rows)},
    )
    for percent in (25, 50):
        saved = resolve(
            tmp_path,
            Policy(strategy="spectrum", analysis_id=key, top_percent=percent),
            True,
        )
        assert len(saved["names"]) == 28 * percent // 100
    custom = resolve(
        tmp_path,
        Policy(
            strategy="custom",
            analysis_id=key,
            based_on=saved["id"],
            include=["q24"],
            exclude=["q0"],
        ),
        True,
    )
    assert "q0" not in custom["names"]
    assert "q0" in stored(tmp_path, saved["id"])["names"]
    control = Policy(
        strategy="random", analysis_id=key, match_selection_id=custom["id"]
    )
    assert resolve(tmp_path, control) == resolve(tmp_path, control)
    assert resolve(tmp_path, control)["trainable"] == custom["trainable"]
    assert (
        len(
            resolve(
                tmp_path,
                Policy(
                    strategy="block_range",
                    analysis_id=key,
                    start_block=21,
                    end_block=27,
                    module_families=["q"],
                ),
            )["names"]
        )
        == 7
    )
    with pytest.raises(ValueError):
        resolve(tmp_path, Policy(strategy="custom", analysis_id=key, include=["foo"]))
    with pytest.raises(ValueError):
        resolve(tmp_path, Policy(strategy="full", analysis_id=key, seed=1))
