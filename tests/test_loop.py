"""Offline contract coverage, with no Hub access or live hardware."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from gradient_gym.api.app import build
from gradient_gym.artifacts.storage import digest, emit, events
from gradient_gym.config.models.recipe import Recipe, Split, load_recipe
from gradient_gym.data.splitting.grouped import partition
from gradient_gym.evaluation.comparison.paired import compare, persist, replay
from gradient_gym.pipeline.preparation import validate


def recipe():
    return load_recipe(Path("configs/experiments/mbpp-sft.yaml"))


def test_groups():
    spec = recipe().data.split
    groups = partition(set(range(385)), spec, "development")
    assert len(groups["train"]) == 346 and len(groups["validation"]) == 39
    assert not set(groups["train"]) & set(groups["validation"])
    quick = partition(set(range(385)), spec, "quick")
    assert quick["validation"] == groups["validation"][:8]
    assert quick["train"] == groups["train"][:16]
    assert (
        len(
            partition(
                set(range(385)), Split(train=1, validation=0, test=0), "development"
            )["train"]
        )
        == 385
    )


@pytest.mark.parametrize("validation", [float("nan"), -1, 0.2])
def test_ratios(validation):
    with pytest.raises(ValueError):
        Split(train=0.9, validation=validation, test=0)


def test_loss_and_schedule():
    r = recipe()
    r.training.loss.name = "sigmoid"
    with pytest.raises(ValueError, match="trl/nll"):
        Recipe.model_validate(r.model_dump())
    r = recipe()
    r.data.split = Split(train=1, validation=0, test=0)
    with pytest.raises(ValueError, match="eval_steps"):
        Recipe.model_validate(r.model_dump())


def test_trace_contract():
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
    rows = [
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
    a = validate(rows, recipe(), "development")
    b = validate(rows[::-1], recipe(), "development")
    assert a["assignments"] == b["assignments"]
    rows[0]["messages"].pop()
    assert validate(rows, recipe(), "development")["rejected"][0]["row"] == 0


def test_paired(tmp_path):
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


def test_duplicate_steps(tmp_path):
    from gradient_gym.artifacts import ExperimentWriter

    path = ExperimentWriter("metrics", root_dir=tmp_path).path
    emit(path, "train", step=1, loss=1.0)
    emit(path, "train", step=1, eval_loss=0.0)
    assert len(events(path)) == 2 and events(path, 1)[0]["eval_loss"] == 0


def test_origin_and_validation():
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
