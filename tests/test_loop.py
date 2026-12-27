"""Offline contract coverage, with no Hub access or live hardware."""

from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from gradient_gym.api.app import build
from gradient_gym.artifacts.storage import Row, digest, emit, events
from gradient_gym.config.models.recipe import Recipe, Split, load_recipe
from gradient_gym.config.profiles import QUICK, resolve_profile
from gradient_gym.data.splitting.grouped import partition
from gradient_gym.data.validation.traces import validate
from gradient_gym.evaluation.comparison.paired import compare, persist, replay


def recipe() -> Recipe:
    return load_recipe(Path("configs/experiments/mbpp-sft.yaml"))


def test_groups() -> None:
    spec = recipe().data.split
    groups = partition(set(range(385)), spec, resolve_profile(recipe(), "development"))
    assert len(groups["train"]) == 346 and len(groups["validation"]) == 39
    assert not set(groups["train"]) & set(groups["validation"])
    quick = partition(set(range(385)), spec, QUICK)
    assert quick["validation"] == groups["validation"][:8]
    assert quick["train"] == groups["train"][:16]
    assert (
        len(
            partition(
                set(range(385)),
                Split(train=1, validation=0, test=0),
                resolve_profile(recipe(), "development"),
            )["train"]
        )
        == 385
    )


@pytest.mark.parametrize("validation", [float("nan"), -1, 0.2])
def test_ratios(validation: float) -> None:
    with pytest.raises(ValueError):
        Split(train=0.9, validation=validation, test=0)


def test_quick_group_boundaries() -> None:
    split = Split(train=2 / 3, validation=1 / 3, test=0)
    groups = partition(set(range(24)), split, QUICK)
    assert len(groups["train"]) == 16 and len(groups["validation"]) == 8
    with pytest.raises(ValueError, match="15 train"):
        partition(set(range(23)), split, QUICK)
    with pytest.raises(ValueError, match="7 validation"):
        partition(set(range(24)), Split(train=0.71, validation=0.29, test=0), QUICK)
    with pytest.raises(ValueError, match="15 train"):
        partition(set(range(24)), Split(train=0.65, validation=0.33, test=0.02), QUICK)


def test_loss_and_schedule() -> None:
    r = recipe()
    r.training.loss.name = "sigmoid"
    with pytest.raises(ValueError, match="trl/nll"):
        Recipe.model_validate(r.model_dump())
    r = recipe()
    r.data.split = Split(train=1, validation=0, test=0)
    with pytest.raises(ValueError, match="eval_steps"):
        Recipe.model_validate(r.model_dump())


def test_trace_contract() -> None:
    tool = {
        "type": "function",
        "function": {
            "name": "run_python",
            "description": "test",
            "parameters": {"properties": {"code": {"type": "string"}}},
        },
    }
    call = {
        "type": "function",
        "function": {"name": "run_python", "arguments": {"code": "x=1"}},
    }
    rows: list[Row] = [
        {
            "task_id": i,
            "tools": [tool],
            "messages": [
                {"role": "user", "content": str(i)},
                {"role": "assistant", "tool_calls": [call]},
                {"role": "tool", "content": "ok"},
            ],
        }
        for i in range(10)
    ]
    a = validate(rows, recipe(), resolve_profile(recipe(), "development"))
    b = validate(rows[::-1], recipe(), resolve_profile(recipe(), "development"))
    assert a["assignments"] == b["assignments"]
    rows[0]["messages"].pop()
    assert (
        validate(rows, recipe(), resolve_profile(recipe(), "development"))["rejected"][
            0
        ]["row"]
        == 0
    )


def test_paired(tmp_path: Path) -> None:
    spec = {"profile": "development", "ids": [1, 2, 3], "attempts": 1}
    rows = [
        {
            "task_id": i,
            "role": role,
            "attempt": 0,
            "passed": p,
            "total": 4,
            "protocol": digest(spec),
        }
        for role, values in [("base", [1, 3, 2]), ("sft", [3, 2, 2])]
        for i, p in enumerate(values, 1)
    ]
    result = persist(tmp_path, rows, spec)
    assert result == replay(tmp_path)
    assert result["gain_pp"] == pytest.approx(100 / 12)
    assert result["better"] == result["worse"] == result["tied"] == 1
    assert result["interval_pp"] == [-25, 50]
    for bad in [
        rows[:-1],
        rows + [rows[-1]],
        rows[:-1] + [dict(rows[-1], total=5)],
        rows[:-1] + [dict(rows[-1], score=0.75)],
        rows[:-1] + [dict(rows[-1], passed=1.5)],
        rows[:-1] + [dict(rows[-1], protocol="other")],
    ]:
        with pytest.raises(ValueError):
            compare(bad, spec)
    assert compare([dict(r, passed=1) for r in rows], spec)["interval_pp"] == [0, 0]


def test_duplicate_steps(tmp_path: Path) -> None:
    from gradient_gym.artifacts import ExperimentWriter

    path = ExperimentWriter("metrics", root_dir=tmp_path).path
    emit(path, "train", step=1, loss=1.0)
    emit(path, "train", step=1, eval_loss=0.0)
    assert len(events(path)) == 2 and events(path, 1)[0]["eval_loss"] == 0


def test_origin_and_validation() -> None:
    origin = "http://127.0.0.1:8765"
    client = TestClient(build(8765), base_url=origin)
    data = client.get("/api/session").json()
    assert client.post("/api/check", json=data["recipe"]).status_code == 403
    headers = {"origin": origin, "x-gg": data["token"]}
    assert (
        client.post("/api/check", headers=headers, json=data["recipe"]).status_code
        == 200
    )
    assert client.post("/api/check", headers=headers, json={}).status_code == 422


def test_all_tests_include_shown_example(monkeypatch: pytest.MonkeyPatch) -> None:
    from contextlib import nullcontext
    from unittest.mock import Mock

    from gradient_gym.evaluation.evaluators import mbpp
    from gradient_gym.evaluation.scoring import select_tests

    task: Row = {
        "task_id": 11,
        "text": "Example",
        "test_setup_code": "",
        "test_list": ["shown", "unseen-a", "unseen-b"],
    }
    session = Mock()
    session.execute.side_effect = lambda code: (code in {"pass", "shown"}, "")
    monkeypatch.setattr(mbpp, "isolated", lambda _: nullcontext(session))
    generate = Mock(return_value="done")
    monkeypatch.setattr(mbpp, "generate", generate)
    tests = select_tests(task)
    passed, error = mbpp.attempt(
        task["text"], task["test_setup_code"], tests, [], None, None, "fake"
    )
    assert not error and (passed, len(tests.scored)) == (1, 3)
    assert generate.call_args.args[2][0]["content"] == mbpp.PROMPT_V1.format(
        text="Example", example="shown"
    )
    assert [call.args[0] for call in session.execute.call_args_list] == [
        "pass",
        "shown",
        "unseen-a",
        "unseen-b",
    ]
    with pytest.raises(ValueError, match="11"):
        select_tests(dict(task, test_list=[]))


def test_seed_sequence_and_protocol_mismatch() -> None:
    from gradient_gym.evaluation.seeds import attempt_seed

    assert [attempt_seed(0, 11, i) for i in range(3)] == [1111, 1112, 1113]
    assert attempt_seed(2**32 - 1, 1, 1) == 101
    spec = {"profile": "quick", "ids": [11], "attempts": 1, "seed": 0}
    rows = [
        {
            "role": role,
            "task_id": 11,
            "seed": 1111,
            "attempt": 0,
            "total": 3,
            "passed": 1,
            "protocol": digest(spec),
        }
        for role in ("base", "sft")
    ]
    with pytest.raises(ValueError, match="seed"):
        compare([rows[0], dict(rows[1], seed=0)], spec)
    with pytest.raises(ValueError, match="incompatible"):
        compare(rows, dict(spec, scoring_policy="different"))


def test_reviewed_profile(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("gradient_gym.api.app.ROOT", tmp_path)
    origin = "http://127.0.0.1:8765"
    client = TestClient(build(8765), base_url=origin)
    headers = {"origin": origin, "x-gg": client.get("/api/session").json()["token"]}
    cfg = recipe()
    job = {
        "recipe": cfg.model_dump(),
        "profile": "quick",
        "action": "run",
        "key": "a" * 32,
    }
    preview = client.post("/api/preview", headers=headers, json=job).json()
    assert preview["effective"] == QUICK.model_dump()
    job["effective"] = {**preview["effective"], "eval_steps": 3}
    assert client.post("/api/runs", headers=headers, json=job).status_code == 400
    del job["effective"]
    cfg.data.split.train = 1
    cfg.data.split.validation = 0
    cfg.training.eval_steps = None
    job.update(recipe=cfg.model_dump(), profile="development")
    effective = client.post("/api/preview", headers=headers, json=job).json()[
        "effective"
    ]
    assert effective["eval_steps"] is None and effective["attempts"] == 0


@pytest.mark.parametrize("name", ["mbpp-hf", "mbpp-local-quick", "mbpp-sft"])
def test_dashboard_normalizes_presets(name: str) -> None:
    origin = "http://127.0.0.1:8765"
    client = TestClient(build(8765), base_url=origin)
    session = client.get("/api/session").json()
    headers = {"origin": origin, "x-gg": session["token"]}
    path = Path(f"configs/experiments/{name}.yaml")
    raw = yaml.safe_load(path.read_text())
    normalized = client.post("/api/check", headers=headers, json=raw)
    assert normalized.json() == load_recipe(path).model_dump()
    if name == "mbpp-hf":
        assert session["remote_preset"] == normalized.json()
    raw.setdefault("artifacts", {})["output_dir"] = "elsewhere"
    assert client.post("/api/check", headers=headers, json=raw).status_code == 400
