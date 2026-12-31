"""Separate confirmed answer memory failures from ambiguous worker exits."""

from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock

import pytest

from gradient_gym.artifacts.scoring_progress import checkpoint, restore
from gradient_gym.evaluation import sandbox
from gradient_gym.pipeline import benchmark_scoring as scoring
from gradient_gym.pipeline.benchmark_design import (
    _PREVIOUS,
    scorer_versions,
    scoring_design,
)


def test_memory_evidence(monkeypatch: pytest.MonkeyPatch) -> None:
    inspect = Mock(return_value=Mock(returncode=0, stdout=b"false"))
    monkeypatch.setattr(sandbox.subprocess, "run", inspect)
    assert not sandbox.confirmed_oom("sample", 137)
    inspect.return_value.stdout = b"true"
    assert sandbox.confirmed_oom("sample", 137)
    assert not sandbox.confirmed_oom("sample", 1)
    inspect.return_value.returncode = 1
    assert not sandbox.confirmed_oom("sample", 137)


def test_only_answer_oom_gets_zero(monkeypatch: pytest.MonkeyPatch) -> None:
    task = {"test_setup_code": "", "test_list": ["assert True"]}
    session = Mock()
    monkeypatch.setattr(scoring, "isolated", lambda image: nullcontext(session))
    session.execute.side_effect = [(True, ""), sandbox.SandboxMemoryLimit()]
    assert scoring.score("test", task, "pass") == scoring.Result(
        0, "memory_limit", "tests"
    )
    session.execute.side_effect = RuntimeError("unconfirmed exit")
    with pytest.raises(RuntimeError):
        scoring.score("test", task, "pass")
    session.execute.side_effect = sandbox.SandboxMemoryLimit()
    task["test_setup_code"] = "pass"
    with pytest.raises(sandbox.SandboxMemoryLimit):
        scoring.score("test", task, "pass")


def test_migration_is_explicit() -> None:
    current = scorer_versions()
    old = [*_PREVIOUS[:2], *current[2:6], _PREVIOUS[2]]
    original = {"protocol": {"software": old}, "reuse": None}
    migrated = scoring_design(original)
    from gradient_gym.pipeline.comparison_lineage import check_migration

    check_migration(original, migrated)
    with pytest.raises(ValueError, match="migration"):
        check_migration(original, {**migrated, "reuse": "forged"})
    with pytest.raises(ValueError, match="migration"):
        check_migration(
            original, {"protocol": {**migrated["protocol"], "seed": 99}, "reuse": None}
        )
    assert migrated["protocol"]["generation_software"] == old
    assert migrated["protocol"]["software"] == current
    assert original["protocol"] == {"software": old}
    with pytest.raises(ValueError):
        scoring_design({**original, "reuse": "cached"})
    old[2] = "changed"
    with pytest.raises(ValueError):
        scoring_design(original)


def test_progress_integrity(tmp_path: Path) -> None:
    checkpoint(tmp_path, "receipt", [{"passed": 1}])
    with pytest.raises(ValueError):
        restore(tmp_path, "other")
    path = tmp_path / "progress.json"
    path.write_text(path.read_text().replace("passed", "changed"))
    with pytest.raises(ValueError):
        restore(tmp_path, "receipt")
