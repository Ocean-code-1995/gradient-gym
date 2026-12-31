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
        scoring,
        "score",
        lambda image, task, answer: (
            scoring.Result(1, "passed", "complete")
            if answer == "pass"
            else scoring.Result(0, "incorrect", "tests")
        ),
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
    from gradient_gym.pipeline.failure_analysis import breakdown
    from gradient_gym.pipeline.statistics import statistics_report

    summary = breakdown(path)
    assert not summary["retained"] and len(summary["rows"]) == 16
    with pytest.raises(ValueError):
        breakdown(path, "reveal", 0)
    report = statistics_report(path)
    assert "Qwen3-0.6B" in report["markdown"] and "Qwen3-1.7B" in report["markdown"]
    assert report["gain_pp"] == 100 and report["verdict"] == "Diagnostic only"
    assert details(path)["comparison"]["candidate_id"] == "Qwen/Qwen3-1.7B"
    assert not (path / ".live/answers.json").exists()
    assert request_job.benchmark
    request_job.benchmark.reuse = request_job.key
    request_job.key = "b" * 32
    reused, _ = review(api.services, tmp_path, request_job)
    assert reused["design"]["reuse"]
    request_job.benchmark.seed = 7
    with pytest.raises(ValueError, match="changed"):
        review(api.services, tmp_path, request_job)


def test_retry(
    tmp_path: Path, request_job: Request, monkeypatch: pytest.MonkeyPatch
) -> None:
    from gradient_gym.artifacts import scoring_receipts as cache
    from gradient_gym.pipeline import scoring_recovery as recovery

    api = Fake()
    fixture(monkeypatch, request_job)
    plan, _ = review(api.services, tmp_path, request_job)
    submit_remote(api.services, tmp_path, request_job, plan["approval"])
    path = locate(request_job.key, tmp_path)
    api.jobs[0].status.stage = "COMPLETED"
    api.outputs = receipt(plan)
    sync(api.services, path)
    original = scoring.score
    interrupted = Mock(
        side_effect=[scoring.Result(0, "incorrect", "tests")] * 5
        + [RuntimeError("private details")]
    )
    monkeypatch.setattr(scoring, "score", interrupted)
    run.execute_benchmark(path)
    assert load_manifest(path).status == "failed"
    status = recovery.recover_scoring(path)
    assert status["state"] == "cached" and status["completed"] == 5
    assert status["failure"]["task"] == 5 and "private details" not in str(status)
    resumed = Mock(wraps=original)
    monkeypatch.setattr(scoring, "score", resumed)
    monkeypatch.setattr(
        recovery, "ready_image", Mock(side_effect=RuntimeError("offline"))
    )
    assert recovery.recover_scoring(path, "retry")["state"] == "blocked"
    monkeypatch.setattr(recovery, "ready_image", lambda expected: expected)
    monkeypatch.setattr(scoring, "image_id", lambda: "isolated")
    monkeypatch.setattr(recovery, "launch", lambda *args: 123)
    with cache.claim(tmp_path, request_job.key) as folder:
        assert recovery.recover_scoring(path, "retry")["state"] == "busy"
        assert (folder / "answers.json").stat().st_mode & 0o077 == 0
    attempt = recovery.recover_scoring(path, "retry")["attempt"]
    assert recovery.recover_scoring(path, "retry")["attempt"] == attempt
    child = locate(attempt, tmp_path)
    run.execute_benchmark(child)
    assert resumed.call_count == 11
    assert not (folder / "progress.json").exists()
    assert resolve_evidence(child)[0].gain_pp == 100
    assert recovery.recover_scoring(path, "retry")["state"] == "succeeded"
    assert not (folder / "answers.json").exists()
    assert len(api.jobs) == 1 and load_manifest(path).status == "failed"
    from gradient_gym.pipeline.comparison_workspace import Comparison, workspace

    ref = "Qwen/Qwen3-0.6B@" + "a" * 40
    cand = "Qwen/Qwen3-1.7B@" + "a" * 40
    pair = Comparison(reference=ref, candidate=cand)
    forward = workspace(tmp_path, pair)
    assert forward["matches"][0]["replay"]
    assert forward["report"]["gain_pp"] == 100
    assert forward["matrix"] == [0, 0, 8, 0]
    assert forward["pairs"][0]["r"]["outcome"] == "incorrect"
    assert "answers" not in forward
    reverse = workspace(tmp_path, Comparison(reference=cand, candidate=ref))
    assert reverse["report"]["interval_pp"] == [-100, -100]
    assert reverse["matrix"] == [0, 8, 0, 0]
    assert reverse["report"]["arms"] == forward["report"]["arms"][::-1]
    assert reverse["report"]["relative_pct"] == -100
    assert "report" not in workspace(
        tmp_path, Comparison(reference=ref, candidate=cand, evaluation="a" * 32)
    )
    assert not workspace(tmp_path / "other", pair)["matches"]
    with pytest.raises(ValueError):
        workspace(tmp_path, Comparison(reference=ref, candidate=ref))
    with pytest.raises(ValueError):
        workspace(tmp_path, Comparison(reference="../private", candidate=cand))
    (path / "remote.json").write_text("{}")
    assert "report" not in workspace(tmp_path, pair)
    assert len(api.jobs) == 1


def test_cache_limits(tmp_path: Path) -> None:
    import time

    from gradient_gym.artifacts import scoring_receipts as cache

    key = "c" * 32
    with cache.claim(tmp_path, key) as folder:
        cache.retain(folder, {"answers": ["private"]}, time.time() + 10)
        with pytest.raises(ValueError):
            cache.answers(folder, "wrong")
        cache.private_save(folder, "index.json", {"expires": 0})
    cache.sweep(tmp_path)
    assert not (folder / "answers.json").exists()
    (folder / "answers.json").symlink_to(tmp_path / "outside")
    with pytest.raises(ValueError, match="Symbolic"):
        with cache.claim(tmp_path, key):
            pass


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


def test_reverse_comparison(
    tmp_path: Path, request_job: Request, monkeypatch: pytest.MonkeyPatch
) -> None:
    from gradient_gym.pipeline.history import details

    fixture(monkeypatch, request_job)
    request_job.recipe.execution = Execution()
    request_job.recipe.artifacts.model = None
    request_job.recipe.evaluation = None
    assert request_job.benchmark
    pair = request_job.benchmark
    pair.reference, pair.candidate = pair.candidate, pair.reference
    monkeypatch.setattr(run, "hardware", lambda: "cuda:0")
    for module in [run, design]:
        monkeypatch.setattr(module, "local_path", lambda *args: tmp_path)
    plan = run.review_local(tmp_path, request_job)
    monkeypatch.setattr(
        run,
        "generate",
        lambda *args: {**receipt(plan), "answers": ["pass"] * 8 + ["fail"] * 8},
    )
    path = locate(run.start_local(tmp_path, request_job, plan["approval"]), tmp_path)
    run.execute_benchmark(path)
    assert resolve_evidence(path)[0].gain_pp == -100
    assert details(path)["comparison"]["reference_id"] == "Qwen/Qwen3-1.7B"
    from fastapi.testclient import TestClient

    from gradient_gym.api.app import build

    origin = "http://127.0.0.1:8765"
    client = TestClient(build(8765, tmp_path), base_url=origin)
    headers = {"origin": origin, "x-gg": client.get("/api/session").json()["token"]}
    body = {
        "reference": pair.reference + "@" + "a" * 40,
        "candidate": pair.candidate + "@" + "a" * 40,
    }
    endpoint = "/api/comparisons/resolve?root=custom"
    response = client.post(endpoint, json=body, headers=headers)
    assert response.status_code == 200
    assert response.json()["report"]["gain_pp"] == -100
    assert (
        client.post(
            endpoint, json={**body, "path": "/tmp"}, headers=headers
        ).status_code
        == 422
    )
    assert client.post(endpoint, json=body).status_code == 403


@pytest.mark.parametrize("delete", [True, False])
def test_private_previews(
    tmp_path: Path, request_job: Request, monkeypatch: pytest.MonkeyPatch, delete: bool
) -> None:
    from gradient_gym.pipeline.failure_analysis import breakdown

    api = Fake()
    fixture(monkeypatch, request_job)
    assert request_job.benchmark
    request_job.benchmark.previews = True
    plan, _ = review(api.services, tmp_path, request_job)
    submit_remote(api.services, tmp_path, request_job, plan["approval"])
    path = locate(request_job.key, tmp_path)
    api.jobs[0].status.stage = "COMPLETED"
    api.outputs = receipt(plan)
    api.outputs["answers"][0] = "<script>private</script>" + "😄" * 3000
    sync(api.services, path)
    run.execute_benchmark(path)
    result = breakdown(path)
    assert "<script>" not in str(result)
    item = breakdown(path, "reveal", 0)
    assert item["truncated"] and len(item["text"].encode()) <= 4096
    assert item["text"].startswith("<script>")
    assert resolve_evidence(path)[0].gain_pp == 100
    if delete:
        breakdown(path, "delete")
    else:
        monkeypatch.setattr("time.time", lambda: result["expires"] + 1)
    with pytest.raises(ValueError):
        breakdown(path, "reveal", 0)
    assert not list(tmp_path.rglob("previews.json"))


@pytest.mark.parametrize(
    ("answer", "kind", "expected"),
    [
        ("", "syntax", "format"),
        ("```js", "syntax", "format"),
        ("bad", "syntax", "syntax"),
        ("bad", "runtime", "runtime"),
        ("bad", None, "unknown"),
    ],
)
def test_answer_failure(
    monkeypatch: pytest.MonkeyPatch, answer: str, kind: str | None, expected: str
) -> None:
    from contextlib import nullcontext

    session = Mock(last_error=kind)
    session.execute.return_value = (False, "do not store")
    monkeypatch.setattr(scoring, "isolated", lambda image: nullcontext(session))
    result = scoring.score("test", {"test_setup_code": ""}, answer)
    assert result.outcome == expected and result.passed == 0


def test_isolated_scoring(monkeypatch: pytest.MonkeyPatch) -> None:
    from contextlib import nullcontext

    session = Mock()
    session.execute.side_effect = [(True, ""), (True, ""), (True, ""), (False, "")]
    monkeypatch.setattr(scoring, "isolated", lambda image: nullcontext(session))
    task = {
        "test_setup_code": "import math",
        "test_list": ["assert True", "assert False"],
    }
    session.last_error = "assertion"
    assert scoring.score("test", task, "```python\npass\n```") == scoring.Result(
        1, "incorrect", "tests"
    )
    assert [c.args[0] for c in session.execute.call_args_list] == [
        "import math",
        "pass",
        "assert True",
        "assert False",
    ]
    session.execute.side_effect = TimeoutError()
    with pytest.raises(TimeoutError):
        scoring.score("test", task, "pass")
    task["test_setup_code"] = ""
    assert scoring.score("test", task, "pass") == scoring.Result(0, "timeout", "answer")
