"""Local evaluation contract using synthetic tasks and disposable fake sessions."""

from contextlib import contextmanager
from pathlib import Path
from unittest.mock import Mock, call

import pytest

from gradient_gym.artifacts.layout import file
from gradient_gym.artifacts.storage import digest, read, save
from gradient_gym.config.models.recipe import load_recipe
from gradient_gym.config.profiles import QUICK
from gradient_gym.evaluation.evaluators import mbpp
from gradient_gym.evaluation.protocol import protocol
from gradient_gym.pipeline import evaluation


@pytest.fixture
def setup_run(tmp_path, monkeypatch):
    recipe = load_recipe(Path("configs/experiments/mbpp-sft.yaml"))
    data = {
        "tasks": [
            {
                "task_id": 11,
                "text": "Example",
                "test_list": ["shown", "hidden"],
                "test_setup_code": "",
            }
        ],
        "tools": [{"type": "function"}],
    }
    monkeypatch.setattr("gradient_gym.evaluation.sandbox.image_id", lambda: "fake")
    monkeypatch.setattr(
        "gradient_gym.execution.devices.select_device", lambda *_: "test"
    )
    monkeypatch.setattr(
        "gradient_gym.execution.capabilities.describe", lambda *_: "test"
    )
    info = protocol(recipe, data, QUICK)
    save(tmp_path / "protocol.json", info)
    save(file(tmp_path, "resolved.json"), recipe.model_dump())
    save(file(tmp_path, "prepared.json"), data)
    save(file(tmp_path, "dataset-report.json"), {"prepared_hash": digest(data)})
    monkeypatch.setattr(evaluation, "load_model", Mock(return_value=(Mock(), Mock())))
    monkeypatch.setattr(evaluation, "emit", Mock())
    monkeypatch.setattr("transformers.set_seed", Mock())
    return info


@pytest.mark.parametrize("role", ["base", "sft"])
def test_attempt_contract(tmp_path, setup_run, monkeypatch, role):
    import transformers

    session = Mock()
    session.execute.side_effect = lambda code: (code not in {"hidden", "bad"}, "result")
    closed = []

    @contextmanager
    def sandbox(image):
        assert image == "fake"
        try:
            yield session
        finally:
            closed.append(True)

    monkeypatch.setattr(mbpp, "isolated", sandbox)
    reply = '<tool_call>{"name":"run_python","arguments":{"code":"bad"}}</tool_call>'
    generate = Mock(side_effect=[reply, "done"])
    monkeypatch.setattr(mbpp, "generate", generate)
    evaluation.run_evaluation(tmp_path, tmp_path, role, tmp_path)
    rows = read(tmp_path / f"{role}.json")
    assert rows == read(tmp_path / f"{role}.partial.json")
    assert rows[0].pop("seconds") >= 0
    assert rows == [
        {
            "role": role,
            "task_id": 11,
            "attempt": 0,
            "passed": 1,
            "total": 2,
            "score": 0.5,
            "error": "tool error",
            "seed": 1153,
            "protocol": digest(setup_run),
        }
    ]
    transformers.set_seed.assert_called_once_with(1153)
    assert closed == [True]
    assert session.execute.call_args_list == [
        call("pass"),
        call("bad"),
        call("shown"),
        call("hidden"),
    ]
    messages = generate.call_args.args[2]
    assert messages[0]["content"] == mbpp.PROMPT_V1.format(
        text="Example", example="shown"
    )
    assert messages[-1] == {"role": "tool", "content": "result"}
    evaluation.emit.assert_called_once_with(tmp_path, role, done=1, total=1, mean=0.5)
