"""Shared saved-run cases for CLI, API and worker eligibility checks."""

from pathlib import Path
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from gradient_gym.api.app import build
from gradient_gym.artifacts.layout import file
from gradient_gym.artifacts.storage import Row, candidate_digest, digest, save
from gradient_gym.artifacts.writer import ExperimentWriter
from gradient_gym.cli import main as cli
from gradient_gym.config.models.recipe import Profile, Recipe, load_recipe
from gradient_gym.config.profiles import resolve_profile
from gradient_gym.pipeline import experiment, processes


def saved_parent(root: Path, case: str) -> tuple[ExperimentWriter, Recipe, Row]:
    recipe = load_recipe(Path("configs/experiments/mbpp-sft.yaml"))
    recipe.artifacts.save.prepared_dataset = case not in ("prepare", "expired")
    recipe.artifacts.save.checkpoints = case != "discarded"
    if case == "no-validation":
        recipe.data.split.train = 1.0
        recipe.data.split.validation = 0.0
        recipe.training.eval_steps = None
    mode: Profile = "smoke" if case == "smoke" else "development"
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
def adapters(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[TestClient, Mock]:
    origin = "http://127.0.0.1:8765"
    client = TestClient(build(8765, tmp_path), base_url=origin)
    client.headers.update(
        {"origin": origin, "x-gg": client.get("/api/session").json()["token"]}
    )
    launch = Mock(return_value=Mock(pid=100))
    monkeypatch.setattr(processes, "subprocess", Mock(Popen=launch))
    monkeypatch.setattr(cli, "wait", lambda path: None)
    return client, launch


PARITY_CASES = [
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
]
