"""Offline acceptance fixtures for analytics and next-day evaluation."""

import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest

from gradient_gym.artifacts import ExperimentReader, ExperimentWriter
from gradient_gym.artifacts.analytics import seal_evaluation
from gradient_gym.artifacts.layout import evaluation_dir
from gradient_gym.artifacts.storage import events, read, save
from gradient_gym.config.models.recipe import load_recipe
from gradient_gym.evaluation.comparison.paired import persist, replay
from gradient_gym.pipeline.analysis import analyze
from gradient_gym.pipeline.experiment import smoke
from gradient_gym.pipeline.history import details, evaluation_path, history


def test_portable_evaluation(tmp_path, monkeypatch):
    now = datetime(2025, 1, 1, 23, 59, tzinfo=UTC)
    root = tmp_path / "original"
    monkeypatch.setattr("gradient_gym.pipeline.experiment.time.sleep", lambda _: None)
    cfg = load_recipe(Path("configs/experiments/mbpp-sft.yaml")).model_dump()
    keys = []
    for name in ["one", "two"]:
        with ExperimentWriter("Example", name, root_dir=root, now=now) as w:
            save(
                w.path / "request.json",
                {"recipe": cfg, "profile": "smoke", "action": "run"},
            )
            w.log_config(cfg)
            smoke(w.path)
            seal_evaluation(w.path, evaluation_path(w.path))
            keys.append(w.run_id)
    snapshot = (w.path / "manifest.json").read_bytes()
    later = uuid4().hex
    folder = evaluation_dir(w.path, later, True, now + timedelta(days=1))
    assert folder.parent.name == "2025-01-02"
    import pyarrow.parquet as pq

    source = evaluation_path(w.path)
    persist(
        folder,
        pq.read_table(source / "attempts.parquet").to_pylist(),
        read(source / "protocol.json"),
    )
    seal_evaluation(w.path, folder)
    assert snapshot == (w.path / "manifest.json").read_bytes()
    copy = tmp_path / "copy"
    shutil.copytree(root, copy, ignore=shutil.ignore_patterns(".live"))
    reader = ExperimentReader(copy)
    assert reader.verify(w.run_id) == []
    assert reader.read_task_scores(w.run_id, later).num_rows == 3
    assert len(history(copy)) == 2
    path = copy / w.path.relative_to(root)
    assert details(path)["result"] == replay(folder)
    assert [r["id"] for r in events(path)] == list(range(1, 18))
    initial = analyze(copy, keys)
    again = analyze(copy, keys, 10000)
    assert initial["id"] != again["id"]
    assert (copy / initial["path"] / "report.md").read_text() == initial["report"]
    assert pq.read_table(copy / again["path"] / "results.parquet").num_rows == 2
    with pytest.raises(ValueError, match="one evaluation"):
        analyze(copy, keys * 2)
    (evaluation_path(path) / "attempts.parquet").write_bytes(b"damaged")
    with pytest.raises(ValueError, match="Damaged"):
        analyze(copy, keys)


def test_flat_config_is_upgraded_only_in_memory(tmp_path):
    legacy = tmp_path / uuid4().hex
    legacy.mkdir()
    cfg = load_recipe(Path("configs/experiments/mbpp-sft.yaml")).model_dump()
    del cfg["artifacts"]
    del cfg["experiment"]["tags"]
    del cfg["experiment"]["run_name"]
    save(legacy / "request.json", {"recipe": cfg, "profile": "quick", "action": "run"})
    save(legacy / "resolved.json", cfg)
    before = {p: p.read_bytes() for p in legacy.iterdir()}
    detail = details(legacy)
    assert detail["legacy"]
    assert detail["resolved"]["experiment"]["tags"] == []
    assert detail["recipe"]["artifacts"]["save"]["prepared_dataset"]
    assert before == {p: p.read_bytes() for p in legacy.iterdir()}
