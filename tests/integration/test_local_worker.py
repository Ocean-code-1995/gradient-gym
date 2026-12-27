"""Exercise the local coordinator without a model, provider or network."""

import fcntl
from pathlib import Path
from unittest.mock import Mock
from uuid import uuid4

import pytest

from gradient_gym.artifacts.layout import locate
from gradient_gym.artifacts.manifest import load_manifest
from gradient_gym.artifacts.storage import events, read, save
from gradient_gym.config.models.recipe import load_recipe
from gradient_gym.pipeline import lifecycle, processes, submission
from gradient_gym.pipeline.history import history


@pytest.fixture
def queued(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(submission, "launch", lambda *_: 123)
    return submission.submit(
        load_recipe(Path("configs/experiments/mbpp-sft.yaml")),
        "development",
        "prepare",
        uuid4().hex,
        root_override=tmp_path,
    )


def terminal(path: Path, status: str) -> None:
    assert load_manifest(path).status == status
    assert [
        row["status"]
        for row in events(path)
        if row.get("status") in {"failed", "cancelled", "succeeded"}
    ] == [status]


@pytest.mark.parametrize(
    "damage", ["syntax", "recipe", "action", "profile", "source", "missing"]
)
def test_malformed_request(queued: Path, damage: str) -> None:
    target = queued / "request.json"
    if damage == "syntax":
        target.write_text("{")
    elif damage == "missing":
        target.unlink()
    else:
        save(
            target, {**read(target), damage: None if damage == "recipe" else "invalid"}
        )
    with pytest.raises((ValueError, FileNotFoundError)):
        lifecycle.execute(queued)
    terminal(queued, "failed")
    assert all(row["status"] == "failed" for row in history(queued.parents[3]))


def test_busy_worker(queued: Path) -> None:
    with (queued.parents[3] / ".worker.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with pytest.raises(BlockingIOError):
            lifecycle.execute(queued)
    terminal(queued, "failed")
    assert "busy" in events(queued)[-1]["error"]


def test_launch_failure(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    key = uuid4().hex
    monkeypatch.setattr(
        processes, "subprocess", Mock(Popen=Mock(side_effect=OSError("launch failed")))
    )
    with pytest.raises(OSError, match="launch failed"):
        submission.submit(
            load_recipe(Path("configs/experiments/mbpp-sft.yaml")),
            "smoke",
            "run",
            key,
            root_override=tmp_path,
        )
    terminal(locate(key, tmp_path), "failed")


@pytest.mark.parametrize("when", ["before", "during"])
def test_cancellation(queued: Path, monkeypatch: pytest.MonkeyPatch, when: str) -> None:
    run = Mock()

    def cancel(*args: object, **kwargs: object) -> Mock:
        (queued / "cancel").touch()
        return Mock(returncode=0)

    run.side_effect = cancel
    monkeypatch.setattr(processes, "subprocess", Mock(run=run))
    monkeypatch.setattr(
        lifecycle, "run_real", lambda path, *_: processes.stage(path, path, "training")
    )
    if when == "before":
        (queued / "cancel").touch()
    lifecycle.execute(queued)
    terminal(queued, "cancelled")
    assert run.call_count == int(when == "during")
    assert not (queued / "evaluation.json").exists()
