"""Portable records and recovery fixtures."""

import shutil
from datetime import datetime
from pathlib import Path
from typing import Never

import pyarrow as pa
import pytest

from gradient_gym.artifacts import ExperimentReader, ExperimentWriter, write_experiment
from gradient_gym.artifacts.layout import component, stamp
from gradient_gym.artifacts.storage import events


def test_records(tmp_path: Path) -> None:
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
def test_exception(tmp_path: Path, exc: type[Exception], status: str) -> None:
    with pytest.raises(exc), ExperimentWriter("test", root_dir=tmp_path) as writer:
        raise exc("token=secret")
    assert ExperimentReader(tmp_path).get_run(writer.run_id)["status"] == status
    assert "secret" not in (writer.path / "manifest.json").read_text()


def test_unsafe(tmp_path: Path) -> None:
    (tmp_path / "link").symlink_to(tmp_path.parent)
    for name in ("../outside", "link/child", "/abs"):
        with pytest.raises(ValueError):
            component(tmp_path, name)


def test_retry_publication(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from gradient_gym.artifacts import writer
    from gradient_gym.artifacts.storage import save

    w = ExperimentWriter("retry", root_dir=tmp_path)
    w.log_metrics("training", 1, loss=0.5)
    save(w.path / ".live/pid.json", 12345)

    def disk_full(*_: object) -> Never:
        raise OSError("full")

    def gone(*_: object) -> Never:
        raise ProcessLookupError()

    with monkeypatch.context() as patch:
        patch.setattr(writer, "export", disk_full)
        with pytest.raises(OSError):
            w.finish("succeeded")
    assert len(events(w.path)) == 1
    with pytest.raises(ValueError, match="publication"):
        w.log_metrics("training", 2, loss=0.25)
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


def test_retention_and_schema(tmp_path: Path) -> None:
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
        save(
            w.path / "checkpoints/manifest.json",
            {"digest": "fixture", "retained": True},
        )
    assert not file(w.path, "prepared.json").exists()
    assert not file(w.path, "candidate").exists()
    assert read(w.path / "checkpoints/manifest.json") == {
        "digest": "fixture",
        "retained": False,
    }
    manifest = w.path / "manifest.json"
    save(manifest, {**read(manifest), "schema_version": "99"})
    with pytest.raises(ValueError, match="Unsupported"):
        ExperimentReader(tmp_path).get_run(w.run_id)


def test_output_is_directory(tmp_path: Path) -> None:
    from gradient_gym.artifacts.layout import check_destination

    f = tmp_path / "file"
    f.touch()
    with pytest.raises(ValueError, match="writable"):
        check_destination(f)


@pytest.mark.parametrize("empty", [True, False])
def test_metric_schema_survives_empty_and_null_histories(
    tmp_path: Path, empty: bool
) -> None:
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


def test_journal_boundaries_and_final_flush(tmp_path: Path) -> None:
    import json

    with ExperimentWriter("cursor", root_dir=tmp_path) as writer:
        path = writer.path
        journal = path / "logs/events.jsonl"
        for step in range(1, 25):
            writer.log_metrics("training", step, loss=0)
        assert not journal.exists()
        writer.log_metrics("training", 25, loss=0, event_id="last")
        snapshot = journal.read_bytes()
        assert len(snapshot.splitlines()) == 25
        writer.log_metrics("training", 25, loss=0, event_id="last")
        writer.log_metrics("training", 26, loss=0)
        assert journal.read_bytes() == snapshot
        assert [e["id"] for e in events(path, 24)] == [25, 26]
    rows = [json.loads(line) for line in journal.read_text().splitlines()]
    assert rows == events(path)
    assert [r["id"] for r in rows] == list(range(1, 28))
    assert rows[-1]["status"] == "succeeded"
    assert ExperimentReader(tmp_path).verify(writer.run_id) == []


def test_failed_journal_refresh_keeps_prior_snapshot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from pathlib import Path

    from gradient_gym.artifacts.events import refresh_journal

    writer = ExperimentWriter("snapshot", root_dir=tmp_path)
    writer.log_metrics("training", 1, loss=1)
    refresh_journal(writer.path)
    journal = writer.path / "logs/events.jsonl"
    snapshot = journal.read_bytes()
    for step in range(2, 25):
        writer.log_metrics("training", step, loss=1)
    replace = Path.replace

    def fail_journal(source: Path, dest: Path) -> None:
        if dest == journal:
            raise OSError("snapshot failed")
        replace(source, dest)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "replace", fail_journal)
        with pytest.raises(OSError, match="snapshot failed"):
            writer.log_metrics("training", 25, event_id=25, loss=0)
    assert journal.read_bytes() == snapshot
    assert list(journal.parent.iterdir()) == [journal]
    assert len(events(writer.path)) == 25
    writer.log_metrics("training", 25, event_id=25, loss=0)
    writer.finish("succeeded")
    assert len(events(writer.path)) == 26
    assert ExperimentReader(tmp_path).verify(writer.run_id) == []


def test_worker_output_follows_commit_and_is_redacted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import json

    from gradient_gym.artifacts.events import publication

    writer = ExperimentWriter("stream", root_dir=tmp_path)
    monkeypatch.setenv("GG_EVENT_STREAM", "/output")
    monkeypatch.setattr(publication, "OUTPUT", tmp_path)
    observed = []

    def inspect(line: str, *, flush: bool) -> None:
        assert flush
        assert line.startswith("GG_EVENT ")
        observed.append(json.loads(line.removeprefix("GG_EVENT ")))
        assert observed == events(writer.path)

    monkeypatch.setattr(publication, "print", inspect, raising=False)
    for _ in range(2):
        writer.log_metrics("training", 2, event_id="a", loss=0, token="private")
    assert len(observed) == 1
    assert observed[0]["token"] == "[redacted]"
    assert json.loads((tmp_path / "event-00000001.json").read_text()) == observed[0]
    with pytest.raises(ValueError, match="Conflicting"):
        writer.log_metrics("training", 2, event_id="a", loss=1)
    assert len(observed) == 1


def test_event_dependencies_are_one_way() -> None:
    import ast
    from pathlib import Path

    from gradient_gym.artifacts import analytics
    from gradient_gym.artifacts.events import store

    root = Path(store.__file__).parent
    for path in [*root.glob("*.py"), Path(analytics.__file__)]:
        forbidden = (
            {"events", "storage"}
            if path.stem == "analytics"
            else {"analytics", "writer", "reader", "storage"}
        )
        if path.stem == "store":
            forbidden.update({"journal", "publication"})
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.ImportFrom):
                assert not set((node.module or "").split(".")) & forbidden
            if isinstance(node, ast.Import):
                for name in node.names:
                    assert not set(name.name.split(".")) & forbidden


def test_identity_preflight_does_not_reserve_groups(tmp_path: Path) -> None:
    from gradient_gym.artifacts.writer import validate_identity

    validate_identity(tmp_path, "My group", "Seed 42")
    assert not list(tmp_path.iterdir())
    with ExperimentWriter("My group", "Seed 42", root_dir=tmp_path):
        pass
    validate_identity(tmp_path, "My group", "Seed 42")
    with pytest.raises(ValueError, match="slug already"):
        validate_identity(tmp_path, "my-group", "Trial")
    with pytest.raises(ValueError, match="path"):
        validate_identity(tmp_path, "My group", "../other")
