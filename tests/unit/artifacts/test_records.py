"""Portable records and recovery fixtures."""

import shutil
from datetime import datetime

import pytest

from gradient_gym.artifacts import ExperimentReader, ExperimentWriter, write_experiment
from gradient_gym.artifacts.layout import component, stamp
from gradient_gym.artifacts.storage import events


def test_records(tmp_path):
    when = datetime.fromisoformat("2026-07-16T00:01:00+02:00")
    key = "a" * 32
    assert stamp(when, "Full SFT", key) == "2026-07-15/220100_full-sft_aaaaaaaa"
    root = tmp_path / "original"
    with ExperimentWriter(
        "MBPP", "Full SFT", root_dir=root, now=when, key=key
    ) as writer:
        writer.log_config({"token": "secret", "method": "sft"})
        for stage in ("training", "validation"):
            writer.log_metrics(stage, 2, loss=0.0, event_id="first")
            writer.log_metrics(stage, 2, loss=0.0, event_id="first")
        with pytest.raises(ValueError, match="Conflicting"):
            writer.log_metrics("training", 2, loss=1.0, event_id="first")
    assert "secret" not in (writer.path / "config/requested.yaml").read_text()
    write_experiment(
        experiment="MBPP",
        run_name="Full SFT",
        key="a" * 8 + "b" * 24,
        root_dir=root,
        now=when,
        config={},
        metrics=[],
    )
    copied = tmp_path / "copy"
    shutil.copytree(root, copied, ignore=shutil.ignore_patterns(".live"))
    reader = ExperimentReader(copied)
    assert len(reader.list_runs(created_before="2026-07-16")) == 2
    assert not reader.list_runs(created_after="2026-07-16")
    assert reader.verify(key) == []
    assert reader.read_metrics(key).num_rows == 2
    path = copied / writer.path.relative_to(root)
    assert events(path) == events(writer.path)
    (path / "summary.json").write_text("broken")
    assert reader.verify(key) == ["summary.json"]


@pytest.mark.parametrize(
    ("exc", "status"), [(RuntimeError, "failed"), (InterruptedError, "cancelled")]
)
def test_exception(tmp_path, exc, status):
    with pytest.raises(exc), ExperimentWriter("test", root_dir=tmp_path) as writer:
        raise exc("token=secret")
    assert ExperimentReader(tmp_path).get_run(writer.run_id)["status"] == status
    assert "secret" not in (writer.path / "manifest.json").read_text()


def test_unsafe(tmp_path):
    (tmp_path / "link").symlink_to(tmp_path.parent)
    for name in ("../outside", "link/child", "/abs"):
        with pytest.raises(ValueError):
            component(tmp_path, name)
