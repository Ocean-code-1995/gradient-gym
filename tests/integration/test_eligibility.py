"""Exercise real local manifests, both adapters and a fake process boundary."""

import sys
from pathlib import Path
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from saved_runs import PARITY_CASES, saved_parent
from saved_runs import adapters as adapters

from gradient_gym.artifacts.layout import discover, file, locate
from gradient_gym.artifacts.storage import read, save
from gradient_gym.artifacts.writer import ExperimentWriter
from gradient_gym.cli import main as cli
from gradient_gym.config.profiles import resolve_profile
from gradient_gym.pipeline import experiment, lifecycle


@pytest.mark.parametrize(("case", "allowed"), PARITY_CASES)
def test_adapter_matrix(
    tmp_path: Path,
    adapters: tuple[TestClient, Mock],
    case: str,
    allowed: set[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, launch = adapters
    w, recipe, request = saved_parent(tmp_path, case)
    actions = client.get(f"/api/runs/{w.run_id}?root=custom").json()["actions"]
    assert {a for a, v in actions.items() if v is None} == allowed
    for action in ("resume", "evaluate", "fresh"):
        permitted = action in allowed
        count = len(list(discover(tmp_path)))
        launches = launch.call_count
        job = {
            "action": action,
            "profile": request["profile"],
            "recipe": recipe.model_dump(),
            "source": w.run_id,
            "key": uuid4().hex,
        }
        for endpoint in ("preview", "runs", "runs"):
            result = client.post(f"/api/{endpoint}?root=custom", json=job)
            assert result.status_code == (200 if permitted else 400), result.text
        argv = [
            "gradient-gym",
            "resume" if action == "resume" else "evaluate",
            "--run",
            w.run_id,
            "--output-dir",
            str(tmp_path),
        ]
        if action != "resume":
            argv.append("--compare-base")
        if action == "fresh":
            argv.append("--fresh")
        monkeypatch.setattr(sys, "argv", argv)
        if permitted:
            cli.main()
            child = locate(launch.call_args.args[0][-1], tmp_path)
            assert read(child / "request.json")["action"] == action
        else:
            with pytest.raises(SystemExit, match="2"):
                cli.main()
        assert launch.call_count == launches + 2 * permitted
        assert len(list(discover(tmp_path))) == count + 2 * permitted


def test_recheck_before_submission_and_worker(
    tmp_path: Path, adapters: tuple[TestClient, Mock]
) -> None:
    client, launch = adapters
    w, recipe, req = saved_parent(tmp_path, "run")
    job = {**req, "action": "evaluate", "source": w.run_id, "key": uuid4().hex}
    assert client.post("/api/preview?root=custom", json=job).status_code == 200
    for change in (
        {"profile": "quick"},
        {"recipe": {**req["recipe"], "experiment": {"name": "other"}}},
        {"source": None},
        {"action": "run"},
    ):
        for endpoint in ("preview", "runs"):
            assert (
                client.post(
                    f"/api/{endpoint}?root=custom", json={**job, **change}
                ).status_code
                == 400
            )
    assert client.post("/api/runs?root=custom", json=job).status_code == 200
    assert (
        client.post(
            "/api/runs?root=custom", json={**job, "action": "fresh"}
        ).status_code
        == 400
    )
    child = locate(job["key"], tmp_path)
    save(file(w.path, "prepared.json"), {})
    assert (
        client.post(
            "/api/runs?root=custom", json={**job, "key": uuid4().hex}
        ).status_code
        == 400
    )
    launch.assert_called_once()
    assert len(list(discover(tmp_path))) == 2
    with pytest.raises(ValueError, match="changed"):
        experiment.run_real(child, job, recipe, resolve_profile(recipe, "development"))
    assert not (w.path / "evaluations").exists()


@pytest.mark.parametrize(
    "action,expected",
    [("evaluate", ["sft"]), ("fresh", ["base", "sft"]), ("changed", ["base"])],
)
def test_baseline_policy_and_failed_child(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, action: str, expected: list[str]
) -> None:
    from gradient_gym.artifacts.layout import evaluation_dir
    from gradient_gym.artifacts.manifest import load_manifest
    from gradient_gym.artifacts.reader import verify

    w, recipe, req = saved_parent(tmp_path, "cached")
    changed = action == "changed"
    if changed:
        action = "fresh"
    snapshot = (w.path / "manifest.json").read_bytes()
    child = ExperimentWriter("fixture", "child", root_dir=tmp_path, parent_run=w.run_id)
    save(child.path / "request.json", {**req, "action": action, "source": w.run_id})
    info = read(evaluation_dir(w.path, w.run_id) / "protocol.json")
    monkeypatch.setattr(experiment, "protocol", lambda *_: info)
    calls = []

    def stage(path: Path, source: Path, name: str) -> None:
        calls.append(name)
        if changed:
            save(file(w.path, "training.json"), {})
        if name == "sft":
            raise RuntimeError("stage failed")

    monkeypatch.setattr(experiment, "stage", stage)
    with pytest.raises(
        ValueError if changed else RuntimeError,
        match="changed" if changed else "stage failed",
    ):
        lifecycle.execute(child.path)
    assert calls == expected
    assert load_manifest(child.path).status == "failed"
    assert not (evaluation_dir(w.path, child.run_id) / "manifest.json").exists()
    assert (w.path / "manifest.json").read_bytes() == snapshot
    assert verify(w.path) == (["training/performance.json"] if changed else [])
