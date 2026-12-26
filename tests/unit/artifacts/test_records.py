"""Portable records and recovery fixtures."""

import shutil
from datetime import datetime

import pyarrow as pa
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


def test_retry_publication(tmp_path, monkeypatch):
    from gradient_gym.artifacts import writer
    from gradient_gym.artifacts.storage import save

    w = ExperimentWriter("retry", root_dir=tmp_path)
    w.log_metrics("training", 1, loss=0.5)
    save(w.path / ".live/pid.json", 12345)

    def disk_full(*_):
        raise OSError("full")

    def gone(*_):
        raise ProcessLookupError()

    with monkeypatch.context() as patch:
        patch.setattr(writer, "export", disk_full)
        with pytest.raises(OSError):
            w.finish("succeeded")
    assert len(events(w.path)) == 1
    monkeypatch.setattr(writer.os, "killpg", lambda *_: None)
    with pytest.raises(ValueError, match="still running"):
        writer.recover(w.path)
    monkeypatch.setattr(writer.os, "killpg", gone)
    assert writer.recover(w.path) == "succeeded"
    assert writer.recover(w.path) == "succeeded"
    assert len(events(w.path)) == 2
    interrupted = ExperimentWriter("retry", root_dir=tmp_path)
    save(interrupted.path / ".live/pid.json", 12345)
    assert writer.recover(interrupted.path) == "interrupted"


def test_retention_and_schema(tmp_path):
    from gradient_gym.artifacts.layout import file
    from gradient_gym.artifacts.storage import read, save

    with ExperimentWriter("retention", root_dir=tmp_path) as w:
        save(
            w.path / "request.json",
            {
                "recipe": {
                    "artifacts": {
                        "save": {"prepared_dataset": False, "checkpoints": False}
                    }
                }
            },
        )
        save(file(w.path, "prepared.json"), {})
        save(file(w.path, "candidate") / "model.json", {})
    assert not file(w.path, "prepared.json").exists()
    assert not file(w.path, "candidate").exists()
    manifest = w.path / "manifest.json"
    save(manifest, {**read(manifest), "schema_version": "99"})
    with pytest.raises(ValueError, match="Unsupported"):
        ExperimentReader(tmp_path).get_run(w.run_id)


def test_output_is_directory(tmp_path):
    from gradient_gym.artifacts.layout import check_destination

    f = tmp_path / "file"
    f.touch()
    with pytest.raises(ValueError, match="writable"):
        check_destination(f)


@pytest.mark.parametrize("empty", [True, False])
def test_metric_schema_survives_empty_and_null_histories(tmp_path, empty):
    reader = ExperimentReader(tmp_path)
    with ExperimentWriter("sparse", root_dir=tmp_path) as writer:
        if not empty:
            writer.log_metrics("training", 1, loss=None, grad_norm=None)
        live = reader.read_metrics(writer.run_id)
    sealed = reader.read_metrics(writer.run_id)
    assert live.equals(sealed, check_metadata=True)
    assert live.schema.metadata == {b"schema_version": b"1.0"}
    assert live.schema.field("step").type == pa.int64()
    for name in (
        "loss",
        "grad_norm",
        "gradient_norm",
        "epoch",
        "learning_rate",
        "train_samples_per_second",
    ):
        assert live.schema.field(name).type == pa.float64()
        assert live[name].to_pylist() == ([] if empty else [None])
    assert reader.verify(writer.run_id) == []
