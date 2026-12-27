"""Local evaluation contract using synthetic tasks and disposable fake sessions."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Literal
from unittest.mock import Mock, call

import pytest

from gradient_gym.artifacts.layout import file
from gradient_gym.artifacts.storage import Row, digest, read, save
from gradient_gym.config.models.recipe import load_recipe
from gradient_gym.config.profiles import QUICK
from gradient_gym.evaluation.contracts import EvaluationContext, Observation
from gradient_gym.evaluation.evaluators import mbpp
from gradient_gym.evaluation.protocol import protocol
from gradient_gym.pipeline import evaluation


@pytest.fixture
def setup_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Row:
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
def test_attempt_contract(
    tmp_path: Path,
    setup_run: Row,
    monkeypatch: pytest.MonkeyPatch,
    role: Literal["base", "sft"],
) -> None:
    import transformers

    session = Mock()
    session.execute.side_effect = lambda code: (code not in {"hidden", "bad"}, "result")
    closed = []

    @contextmanager
    def sandbox(image: str) -> Iterator[Mock]:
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
    assert isinstance(transformers.set_seed, Mock)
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
    assert isinstance(evaluation.emit, Mock)
    evaluation.emit.assert_called_once_with(tmp_path, role, done=1, total=1, mean=0.5)


@pytest.mark.parametrize("failure", ["invalid tool call", "timeout", "setup"])
def test_attempt_failure_closes_session(
    tmp_path: Path, setup_run: Row, monkeypatch: pytest.MonkeyPatch, failure: str
) -> None:
    closed = []

    @contextmanager
    def sandbox(image: str) -> Iterator[Mock]:
        session = Mock()
        session.execute.return_value = (failure != "setup", "")
        try:
            yield session
        finally:
            closed.append(True)

    monkeypatch.setattr(mbpp, "isolated", sandbox)
    generate = Mock(return_value="<tool_call>{}</tool_call>")
    if failure == "timeout":
        generate.side_effect = TimeoutError
    monkeypatch.setattr(mbpp, "generate", generate)
    if failure == "setup":
        with pytest.raises(RuntimeError, match="Invalid test setup"):
            evaluation.run_evaluation(tmp_path, tmp_path, "base", tmp_path)
        assert not (tmp_path / "base.json").exists()
    else:
        evaluation.run_evaluation(tmp_path, tmp_path, "base", tmp_path)
        row = read(tmp_path / "base.json")[0]
        assert (row["passed"], row["total"], row["error"]) == (0, 2, failure)
    assert closed == [True]


def test_cancel_between_attempts(
    tmp_path: Path, setup_run: Row, monkeypatch: pytest.MonkeyPatch
) -> None:
    save(tmp_path / "protocol.json", dict(setup_run, attempts=2))

    @contextmanager
    def sandbox(image: str) -> Iterator[Mock]:
        session = Mock()
        session.execute.return_value = (True, "")
        yield session

    monkeypatch.setattr(mbpp, "isolated", sandbox)
    generate = Mock(return_value="done")
    monkeypatch.setattr(mbpp, "generate", generate)
    monkeypatch.setattr(
        evaluation, "emit", lambda *a, **kw: (tmp_path / "cancel").touch()
    )
    with pytest.raises(InterruptedError):
        evaluation.run_evaluation(tmp_path, tmp_path, "base", tmp_path)
    assert len(read(tmp_path / "base.partial.json")) == 1
    assert not (tmp_path / "base.json").exists()
    generate.assert_called_once()


class SyntheticEvaluator:
    def __init__(self, count: int = 1) -> None:
        self.count = count

    def evaluate(self, context: EvaluationContext) -> Iterator[Observation]:

        assert context.tasks[0].tests.example == "shown"
        assert context.tools == [{"type": "function"}]
        for _ in range(self.count):
            passed = 1 if context.role == "base" else 2
            yield Observation(
                task_id=11,
                role=context.role,
                attempt=0,
                seed=1153,
                protocol=context.settings.fingerprint,
                passed=passed,
                total=2,
                score=passed / 2,
                error="",
                seconds=0.0,
            )


@pytest.mark.parametrize("count", [0, 2])
def test_reject_incomplete_or_duplicate(
    tmp_path: Path, setup_run: Row, count: int
) -> None:
    with pytest.raises(ValueError, match="Incomplete|Duplicate"):
        evaluation.run_evaluation(
            tmp_path, tmp_path, "base", tmp_path, evaluator=SyntheticEvaluator(count)
        )
    assert not (tmp_path / "base.json").exists()


@pytest.mark.parametrize("failure", ["generation", "harness", "payload", "tests"])
def test_preflight_before_weights(tmp_path: Path, setup_run: Row, failure: str) -> None:
    if failure in ("generation", "harness"):
        save(tmp_path / "protocol.json", dict(setup_run, **{failure: "changed"}))
    else:
        data = read(file(tmp_path, "prepared.json"))
        data["tasks"][0]["test_list"] = []
        save(file(tmp_path, "prepared.json"), data)
        if failure == "tests":
            save(file(tmp_path, "dataset-report.json"), {"prepared_hash": digest(data)})
    with pytest.raises(ValueError, match="changed|non-empty"):
        evaluation.run_evaluation(tmp_path, tmp_path, "base", tmp_path)
    assert isinstance(evaluation.load_model, Mock)
    evaluation.load_model.assert_not_called()


def test_synthetic_evaluator_through_storage(tmp_path: Path, setup_run: Row) -> None:
    from gradient_gym.artifacts import ExperimentReader, ExperimentWriter
    from gradient_gym.artifacts.analytics import seal_evaluation
    from gradient_gym.artifacts.layout import evaluation_dir
    from gradient_gym.evaluation.baseline import reusable_baseline
    from gradient_gym.evaluation.comparison.paired import persist, replay

    with ExperimentWriter("local", root_dir=tmp_path) as writer:
        folder = evaluation_dir(writer.path, writer.run_id, True)
        save(
            writer.path / "evaluation.json",
            {"run": writer.run_id, "evaluation": writer.run_id},
        )
        save(folder / "protocol.json", setup_run)
        for role in ("base", "sft"):
            evaluation.run_evaluation(
                tmp_path, folder, role, writer.path, evaluator=SyntheticEvaluator()
            )
        base = read(folder / "base.json")
        result = persist(folder, base + read(folder / "sft.json"), setup_run)
        seal_evaluation(writer.path, folder)
    assert result == replay(folder)
    assert result["interval_pp"] == [50, 50]
    assert result["verdict"] == "diagnostic only"
    assert reusable_baseline(writer.path, setup_run) == base
    assert reusable_baseline(writer.path, dict(setup_run, harness="older")) is None
    reader = ExperimentReader(tmp_path)
    assert not reader.verify(writer.run_id)
    assert reader.read_task_scores(writer.run_id, writer.run_id).num_rows == 1


def test_evaluator_import_is_lightweight() -> None:
    import subprocess
    import sys

    subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            "import sys; from gradient_gym.evaluation.evaluators.mbpp import MBPPEvaluator; "
            "assert not {'torch', 'transformers', 'trl'} & sys.modules.keys()",
        ],
        check=True,
    )
