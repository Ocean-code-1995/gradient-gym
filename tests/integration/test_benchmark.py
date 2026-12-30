"""Offline integration checks for standalone comparisons."""

from pathlib import Path
from unittest.mock import Mock

import pytest
from fake_jobs import Fake
from fake_jobs import request_job as request_job

from gradient_gym.artifacts.layout import locate
from gradient_gym.artifacts.manifest import load_manifest
from gradient_gym.artifacts.storage import Row, digest
from gradient_gym.config.models.execution import Execution
from gradient_gym.execution import benchmark
from gradient_gym.pipeline import benchmark_design as design
from gradient_gym.pipeline import benchmark_run as run
from gradient_gym.pipeline import benchmark_scoring as scoring
from gradient_gym.pipeline.benchmark_models import Pair
from gradient_gym.pipeline.evidence import resolve_evidence
from gradient_gym.pipeline.quotes import Request, review
from gradient_gym.pipeline.remote import submit_remote, sync


def fixture(monkeypatch: pytest.MonkeyPatch, req: Request) -> None:
    req.stage = "evaluation"
    req.benchmark = Pair(
        seed=42,
        temperature=0.8,
        reference="Qwen/Qwen3-0.6B",
        candidate="Qwen/Qwen3-1.7B",
    )
    for module in [design, scoring]:
        monkeypatch.setattr(module, "image_id", lambda: "isolated")
    for owner in [benchmark, scoring]:
        monkeypatch.setattr(
            owner,
            "tasks",
            lambda n: [{"task_id": i, "test_list": ["assert True"]} for i in range(n)],
        )
    monkeypatch.setattr(design, "public", lambda item: item.update(revision="a" * 40))
    monkeypatch.setattr(
        scoring, "score", lambda image, task, answer: int(answer == "pass")
    )
    monkeypatch.setattr(run, "launch", lambda *args: 123)


def receipt(plan: Row) -> Row:
    return {
        "version": 1,
        "key": plan["key"],
        "design": digest(plan["design"]),
        "device": "cuda:0",
        "answers": ["fail"] * 8 + ["pass"] * 8,
    }


def test_jobs_pair(
    tmp_path: Path, request_job: Request, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = Fake()
    fixture(monkeypatch, request_job)
    plan, _ = review(api.services, tmp_path, request_job)
    assert not api.writes and plan["estimate"] is None
    for _ in range(2):
        submit_remote(api.services, tmp_path, request_job, plan["approval"])
    assert len(api.jobs) == 1 and not api.jobs[0].options["secrets"]
    path = locate(request_job.key, tmp_path)
    from gradient_gym.pipeline.history import details

    api.logs = [
        "GG_BENCH base 4 8",
        "GG_BENCH base 1 8",
        "GG_BENCH sft 9 8",
        "GG_BENCH sft 3 100",
    ]
    sync(api.services, path)
    sync(api.services, path)
    snapshot = details(path)
    assert snapshot["design"] == plan["design"]
    assert [e["step"] for e in snapshot["events"] if e["stage"] in ("base", "sft")] == [
        4
    ]
    api.jobs[0].status.stage = "COMPLETED"
    api.outputs = receipt(plan)
    with pytest.raises(ValueError):
        scoring.validate(plan, {**api.outputs, "answers": []})
    sync(api.services, path)
    assert load_manifest(path).status == "running"
    run.execute_benchmark(path)
    assert resolve_evidence(path)[0].gain_pp == 100
    assert not (path / ".live/answers.json").exists()
    assert request_job.benchmark
    request_job.benchmark.reuse = request_job.key
    request_job.key = "b" * 32
    reused, _ = review(api.services, tmp_path, request_job)
    assert reused["design"]["reuse"]
    request_job.benchmark.seed = 7
    with pytest.raises(ValueError, match="changed"):
        review(api.services, tmp_path, request_job)


def test_local_pair(
    tmp_path: Path, request_job: Request, monkeypatch: pytest.MonkeyPatch
) -> None:
    fixture(monkeypatch, request_job)
    request_job.recipe.execution = Execution()
    monkeypatch.setattr(run, "hardware", lambda: "cuda:0")
    for module in [run, design]:
        monkeypatch.setattr(module, "local_path", lambda *args: tmp_path)
    monkeypatch.setattr(
        design, "image_id", Mock(side_effect=RuntimeError("Start Docker"))
    )
    with pytest.raises(ValueError, match="Docker"):
        run.review_local(tmp_path, request_job)
    monkeypatch.setattr(design, "image_id", lambda: "isolated")
    plan = run.review_local(tmp_path, request_job)
    monkeypatch.setattr(run, "generate", lambda *args: receipt(plan))
    with pytest.raises(ValueError):
        run.start_local(tmp_path, request_job, "bad")
    path = locate(run.start_local(tmp_path, request_job, plan["approval"]), tmp_path)
    run.execute_benchmark(path)
    assert resolve_evidence(path)[0].gain_pp == 100
