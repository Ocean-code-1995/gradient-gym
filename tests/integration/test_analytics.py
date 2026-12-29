"""Offline acceptance fixtures for analytics and next-day evaluation."""

import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest

from gradient_gym.artifacts import ExperimentReader, ExperimentWriter
from gradient_gym.artifacts.analytics import seal_evaluation
from gradient_gym.artifacts.layout import evaluation_dir
from gradient_gym.artifacts.storage import Row, events, read, save
from gradient_gym.config.models.recipe import load_recipe
from gradient_gym.config.profiles import QUICK
from gradient_gym.evaluation.comparison.paired import persist, replay
from gradient_gym.pipeline.analysis import analyze
from gradient_gym.pipeline.history import details, evaluation_path, history
from gradient_gym.pipeline.smoke import smoke


def test_portable_evaluation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    now = datetime(2025, 1, 1, 23, 59, tzinfo=UTC)
    root = tmp_path / "original"
    monkeypatch.setattr("gradient_gym.pipeline.smoke.time.sleep", lambda _: None)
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
    from fastapi.testclient import TestClient

    from gradient_gym.api.app import build
    from gradient_gym.pipeline.statistics import statistics_report

    preview = statistics_report(path)
    assert preview["verdict"] == "Diagnostic only"
    assert "path" not in preview
    client = TestClient(build(8765, copy), base_url="http://127.0.0.1:8765")
    headers = {
        "origin": "http://127.0.0.1:8765",
        "x-gg": client.get("/api/session").json()["token"],
    }
    url = f"/api/runs/{w.run_id}/analysis?root=custom"
    assert client.post(url, headers=headers).json() == preview
    endpoint = f"/api/runs/{w.run_id}/observations?root=custom"
    assert client.post(endpoint).status_code == 403
    assert (
        client.post(endpoint.replace("custom", "unknown"), headers=headers).status_code
        == 400
    )
    page = client.post(endpoint + "&task=1", headers=headers).json()
    assert page["rows"] == [{"attempt": 0, "base": 0.25, "sft": 0.75}]
    assert client.post(endpoint + "&task=99", headers=headers).status_code == 400
    import io

    exported = pq.read_table(io.BytesIO(client.post(endpoint, headers=headers).content))
    assert exported.num_rows == 6
    assert set(exported.column_names) == {
        "attempt",
        "task_id",
        "role",
        "passed",
        "total",
        "score",
        "protocol",
    }
    assert client.post(url + "&persist=true").status_code == 403
    assert (
        client.post(url, headers=headers, json={"statistics": {"seed": -1}}).status_code
        == 422
    )
    publication = client.post(
        url + "&persist=true", headers=headers, json={"statistics": {"seed": 11}}
    ).json()
    assert publication["settings"]["seed"] == 11
    saved = copy / publication["path"]
    assert (saved / "report.md").read_text() == publication["markdown"]
    assert read(saved / "analysis.json")["source_sha256"] == preview["source_sha256"]
    assert reader.verify(w.run_id) == []
    route = "/api/contrasts?root=custom"
    report = client.post(route, headers=headers, json={"ids": keys}).json()
    assert report["reference"] == keys[0]
    assert report["rows"][1]["paired"]["gain_pp"] == 0
    assert report["rows"][1]["paired"]["tied"] == 3
    initial = analyze(copy, keys)
    again = analyze(copy, keys, 10000)
    assert initial["id"] != again["id"]
    metadata = read(source / "manifest.json")["metadata"]
    assert metadata["origin"] == "synthetic"
    assert metadata["bootstrap_draws"] == 5000
    assert metadata["bootstrap_seed"] == 0
    analysis = read(copy / again["path"] / "manifest.json")["metadata"]
    assert (analysis["origin"], analysis["draws"], analysis["seed"]) == (
        "replay",
        10000,
        0,
    )
    assert read(evaluation_path(path) / "manifest.json")["metadata"] == metadata
    assert (copy / initial["path"] / "report.md").read_text() == initial["report"]
    assert pq.read_table(copy / again["path"] / "results.parquet").num_rows == 2
    comparisons = (copy / initial["path"]).parents[1]
    existing = set(comparisons.rglob("*"))
    with pytest.raises(ValueError, match="one evaluation"):
        analyze(copy, keys * 2)
    (evaluation_path(path) / "attempts.parquet").write_bytes(b"damaged")
    broken = client.post(route, headers=headers, json={"ids": keys}).json()
    assert "paired" not in broken["rows"][1]
    assert "Damaged" in broken["rows"][1]["reason"]
    assert client.post(endpoint, headers=headers).status_code == 400
    with pytest.raises(ValueError, match="Damaged"):
        statistics_report(path, persist=True)
    with pytest.raises(ValueError, match="Damaged"):
        analyze(copy, keys)
    assert set(comparisons.rglob("*")) == existing


def test_only_dated_runs_and_evaluations_are_visible(tmp_path: Path) -> None:
    key = uuid4().hex
    flat = tmp_path / key
    flat.mkdir()
    save(flat / "request.json", {})
    with ExperimentWriter("current", root_dir=tmp_path) as writer:
        (writer.path / "evaluations" / key).mkdir(parents=True)
    reader = ExperimentReader(tmp_path)
    assert [item["run_id"] for item in reader.list_runs()] == [writer.run_id]
    assert history(tmp_path) == []
    with pytest.raises(FileNotFoundError):
        reader.get_run(key)
    with pytest.raises(FileNotFoundError):
        evaluation_dir(writer.path, key)
    assert (flat / "request.json").read_text() == "{}"


def test_baseline_has_no_bootstrap(tmp_path: Path) -> None:
    with ExperimentWriter("baseline", root_dir=tmp_path) as writer:
        folder = evaluation_dir(writer.path, writer.run_id, True)
        save(folder / "protocol.json", {"profile": "quick"})
        save(folder / "base.json", [])
        seal_evaluation(writer.path, folder)
        meta = read(folder / "manifest.json")["metadata"]
        assert "bootstrap_draws" not in meta and "bootstrap_seed" not in meta
        assert meta["origin"] == "baseline"


def test_legacy_replay_preserves_source(tmp_path: Path) -> None:
    from gradient_gym.artifacts.analytics import parquet

    spec = {"profile": "development", "ids": [11], "attempts": 1, "seed": 0}
    old_digest = "1e48d2fadffd9bd060ebf07530dafb59ebc056fbe144a228b8426eb5815ea8a9"
    rows = [
        {
            "task_id": 11,
            "attempt": 0,
            "seed": 1111,
            "role": role,
            "passed": passed,
            "total": 3,
            "protocol": old_digest,
        }
        for role, passed in [("base", 1), ("sft", 2)]
    ]
    save(tmp_path / "protocol.json", spec)
    parquet(tmp_path / "attempts.parquet", rows)
    save(tmp_path / "comparison.json", {"base": 1 / 3, "sft": 2 / 3, "protocol": spec})
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    result = replay(tmp_path, 10000)
    assert (result["base"], result["sft"], result["protocol"]) == (1 / 3, 2 / 3, spec)
    assert result["bootstrap_draws"] == 10000 and result["bootstrap_seed"] == 0
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == before


def test_local_protocol_and_report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from gradient_gym.artifacts.storage import digest
    from gradient_gym.evaluation.protocol import protocol

    monkeypatch.setattr(
        "gradient_gym.execution.devices.select_device", lambda *_: "test"
    )
    monkeypatch.setattr(
        "gradient_gym.execution.capabilities.describe", lambda *_: "test"
    )
    monkeypatch.setattr("gradient_gym.evaluation.sandbox.image_id", lambda: "fake")
    cfg = load_recipe(Path("configs/experiments/mbpp-sft.yaml"))
    data = {
        "tasks": [{"task_id": 11, "test_list": ["shown", "other", "last"]}],
        "tools": [],
    }
    spec = protocol(cfg, data, QUICK)
    assert spec["seed_policy"] == "task-101-attempt-u32-v1"
    assert spec["scoring_policy"] == "mbpp-all-tests-including-example-v1"
    rows = [
        {
            "task_id": 11,
            "role": role,
            "attempt": 0,
            "total": 3,
            "passed": 1,
            "seed": (spec["seed"] + 1111) % 2**32,
            "protocol": digest(spec),
        }
        for role in ("base", "sft")
    ]
    with ExperimentWriter("local", root_dir=tmp_path) as writer:
        key = writer.log_evaluation({"protocol": spec, "attempts": rows})
        folder = evaluation_dir(writer.path, key)
        meta = read(folder / "manifest.json")["metadata"]
        assert meta == {
            "origin": "paired",
            "protocol": digest(spec),
            "bootstrap_draws": 5000,
            "bootstrap_seed": 0,
        }
        assert "including the shown example" in (folder / "report.md").read_text()
        assert replay(folder)["base"] == 1 / 3
    data["tasks"].append({"task_id": 12, "test_list": []})
    with pytest.raises(ValueError, match="Task 12"):
        protocol(cfg, data, QUICK)


def test_sparse_metrics_match_live_and_portable_reads(tmp_path: Path) -> None:
    import pyarrow.parquet as pq

    reader = ExperimentReader(tmp_path)
    with ExperimentWriter("metrics", root_dir=tmp_path) as w:
        w.log_metrics("training", 1, loss=0.2)
        initial = reader.read_metrics(w.run_id)
        w.log_metrics("training", 2, loss=0.1, grad_norm=0, learning_rate=0.0)
        w.log_metrics("training", 2, eval_loss=0.0)
        for _ in range(2):
            w.log_metrics(
                "training",
                4,
                loss=0.0,
                eval_loss=0.3,
                gradient_norm=1.5,
                attempt=w.run_id,
                event_id=4,
            )
        live = reader.read_metrics(w.run_id)
    path = w.path / "training/metrics.parquet"
    assert initial.schema.equals(live.schema, check_metadata=True)
    assert live["grad_norm"].to_pylist() == [None, 0.0, None, None, None]
    assert live["learning_rate"].to_pylist() == [None, 0.0, None, None, None]
    assert live["gradient_norm"].to_pylist()[-1] == 1.5
    assert live["attempt"].to_pylist()[-2:] == [w.run_id, w.run_id]
    assert live["id"].to_pylist() == [1, 2, 3, 4, 4]
    assert live["step"].to_pylist() == [1, 2, 2, 4, 4]
    assert live["stage"].to_pylist() == [
        "training",
        "training",
        "validation",
        "validation",
        "training",
    ]
    assert live["loss"].to_pylist() == [0.2, 0.1, 0.0, 0.3, 0.0]
    assert live.equals(pq.read_table(path), check_metadata=True)
    assert live.equals(reader.read_metrics(w.run_id), check_metadata=True)
    assert reader.verify(w.run_id) == []


def test_read_historical_metrics_without_normalizing(tmp_path: Path) -> None:
    from gradient_gym.artifacts.analytics import parquet

    with ExperimentWriter("legacy", root_dir=tmp_path) as w:
        path = w.path / "training/metrics.parquet"
        parquet(path, [{"step": 1, "gradient_norm": 2.0}])
    before = path.read_bytes()
    reader = ExperimentReader(tmp_path)
    assert reader.read_metrics(w.run_id).to_pylist() == [
        {"step": 1, "gradient_norm": 2.0}
    ]
    assert path.read_bytes() == before
    assert reader.verify(w.run_id) == []


def test_manifest_last_and_terminal_retry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from gradient_gym.artifacts import writer

    run = ExperimentWriter("publication", root_dir=tmp_path)
    reader = ExperimentReader(tmp_path)
    run.log_metrics("training", 1, loss=0.2)
    live = reader.read_metrics(run.run_id)
    manifest = run.path / "manifest.json"

    def interrupt(path: Path, record: Row) -> None:
        assert path == manifest
        assert record["status"] == "succeeded"
        assert (run.path / "training/metrics.parquet").exists()
        assert read(manifest)["status"] == "running"
        assert events(run.path, 1) == []
        assert live.equals(reader.read_metrics(run.run_id), check_metadata=True)
        with pytest.raises(ValueError, match="not yet sealed"):
            reader.verify(run.run_id)
        raise OSError("manifest unavailable")

    with monkeypatch.context() as patch:
        patch.setattr(writer, "save", interrupt)
        with pytest.raises(OSError, match="manifest unavailable"):
            run.finish("succeeded", rows=10)
    with pytest.raises(ValueError, match="original status"):
        run.finish("failed")
    run.finish("succeeded", rows=99)
    assert read(manifest)["metadata"]["rows"] == 10
    assert [r["status"] for r in events(run.path, 1)] == ["succeeded"]
    assert live.equals(reader.read_metrics(run.run_id), check_metadata=True)
    assert reader.verify(run.run_id) == []
