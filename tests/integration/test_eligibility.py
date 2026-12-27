"""Exercise real local manifests, both adapters and a fake process boundary."""

import sys
from pathlib import Path
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from gradient_gym.api.app import build
from gradient_gym.artifacts.layout import discover, file, locate
from gradient_gym.artifacts.storage import candidate_digest, digest, read, save
from gradient_gym.artifacts.writer import ExperimentWriter
from gradient_gym.cli import main as cli
from gradient_gym.config.models.recipe import load_recipe
from gradient_gym.config.profiles import resolve_profile
from gradient_gym.pipeline import experiment


def parent(root, case):
    recipe = load_recipe(Path("configs/experiments/mbpp-sft.yaml"))
    recipe.artifacts.save.prepared_dataset = case not in ("prepare", "expired")
    recipe.artifacts.save.checkpoints = case != "discarded"
    if case == "no-validation":
        recipe.data.split.train = 1.0
        recipe.data.split.validation = 0.0
        recipe.training.eval_steps = None
    mode = "smoke" if case == "smoke" else "development"
    action = (
        case
        if case in ("prepare", "baseline", "validate", "resume", "evaluate", "fresh")
        else "run"
    )
    w = ExperimentWriter("fixture", root_dir=root)
    path = w.path
    request = {
        "action": action,
        "recipe": recipe.model_dump(),
        "profile": mode,
        "effective": resolve_profile(recipe, mode).model_dump(),
    }
    save(path / "request.json", request)
    w.log_config(recipe.model_dump())
    if case == "remote":
        save(path / "remote.json", {})
    tasks = (
        []
        if case == "no-validation"
        else [{"task_id": 1, "test_list": ["assert True"]}]
    )
    data = {
        "tasks": tasks,
        "tools": [],
        "partitions": {"train": [{}]},
        "raw": {"train": [{}]},
    }
    split = {"assignments": {"train": [2], "validation": [t["task_id"] for t in tasks]}}
    save(file(path, "prepared.json"), data)
    save(file(path, "split-manifest.json"), split)
    save(file(path, "dataset-report.json"), {**split, "prepared_hash": digest(data)})
    folder = file(path, "candidate")
    weights = folder / "model.safetensors"
    if action not in ("prepare", "baseline", "validate"):
        folder.mkdir(parents=True)
        weights.write_bytes(b"fixture")
        save(
            file(path, "training.json"),
            {
                "candidate_digest": candidate_digest(folder),
                "weight_update": True,
                "parameters": 1,
                "steps": 0 if case == "invalid" else 1,
                "seconds": 1.0,
            },
        )
    if case == "cached":
        from gradient_gym.artifacts.analytics import seal_evaluation
        from gradient_gym.artifacts.layout import evaluation_dir
        from gradient_gym.evaluation.seeds import attempt_seed

        info = {"attempts": 3, "ids": [1], "seed": 42, "profile": "development"}
        folder = evaluation_dir(path, w.run_id, True)
        save(path / "evaluation.json", {"run": w.run_id, "evaluation": w.run_id})
        save(folder / "protocol.json", info)
        save(
            folder / "base.json",
            [
                {
                    "role": "base",
                    "task_id": 1,
                    "attempt": i,
                    "protocol": digest(info),
                    "seed": attempt_seed(42, 1, i),
                    "passed": 1,
                    "total": 1,
                    "score": 1.0,
                }
                for i in range(3)
            ],
        )
        seal_evaluation(path, folder)
    if case != "running":
        w.finish(
            case if case in ("failed", "interrupted", "cancelled") else "succeeded"
        )
    if case == "deleted":
        weights.unlink()
    if case == "changed":
        weights.write_bytes(b"changed")
    if case in experiment.PREPARED_FILES:
        file(path, case).unlink()
    return w, recipe, request


@pytest.fixture
def adapters(tmp_path, monkeypatch):
    origin = "http://127.0.0.1:8765"
    client = TestClient(build(8765, tmp_path), base_url=origin)
    client.headers.update(
        {"origin": origin, "x-gg": client.get("/api/session").json()["token"]}
    )
    launch = Mock(return_value=Mock(pid=100))
    monkeypatch.setattr(experiment, "subprocess", Mock(Popen=launch))
    monkeypatch.setattr(cli, "wait", lambda path: None)
    return client, launch


@pytest.mark.parametrize(
    ("case", "allowed"),
    [
        *((case, {"resume", "evaluate", "fresh"}) for case in ("run", "resume")),
        *(
            (case, {"resume"})
            for case in (
                "prepare",
                "baseline",
                "no-validation",
                "invalid",
                "deleted",
                "changed",
                "discarded",
            )
        ),
        *(
            (case, set())
            for case in (
                "failed",
                "running",
                "interrupted",
                "cancelled",
                "validate",
                "smoke",
                "remote",
                "expired",
                "evaluate",
                "fresh",
                *experiment.PREPARED_FILES,
            )
        ),
    ],
)
def test_adapter_matrix(tmp_path, adapters, case, allowed, monkeypatch):
    client, launch = adapters
    w, recipe, request = parent(tmp_path, case)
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


def test_recheck_before_submission_and_worker(tmp_path, adapters):
    client, launch = adapters
    w, recipe, req = parent(tmp_path, "run")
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
def test_baseline_policy_and_failed_child(tmp_path, monkeypatch, action, expected):
    from gradient_gym.artifacts.layout import evaluation_dir
    from gradient_gym.artifacts.manifest import load_manifest
    from gradient_gym.artifacts.reader import verify

    w, recipe, req = parent(tmp_path, "cached")
    changed = action == "changed"
    if changed:
        action = "fresh"
    snapshot = (w.path / "manifest.json").read_bytes()
    child = ExperimentWriter("fixture", "child", root_dir=tmp_path, parent_run=w.run_id)
    save(child.path / "request.json", {**req, "action": action, "source": w.run_id})
    info = read(evaluation_dir(w.path, w.run_id) / "protocol.json")
    monkeypatch.setattr(experiment, "protocol", lambda *_: info)
    monkeypatch.setattr(experiment, "ROOT", tmp_path)
    calls = []

    def stage(path, source, name):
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
        experiment.execute(child.path)
    assert calls == expected
    assert load_manifest(child.path).status == "failed"
    assert not (evaluation_dir(w.path, child.run_id) / "manifest.json").exists()
    assert (w.path / "manifest.json").read_bytes() == snapshot
    assert verify(w.path) == (["training/performance.json"] if changed else [])
