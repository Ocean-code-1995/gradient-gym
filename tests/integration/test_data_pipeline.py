"""Offline preparation through the real course loader and TRL collator."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from gradient_gym.artifacts.layout import file
from gradient_gym.artifacts.storage import Row, digest, read, save
from gradient_gym.config.models.recipe import Recipe, Split, load_recipe
from gradient_gym.config.profiles import EffectiveProfile, resolve_profile
from gradient_gym.data.pipeline import DataPipeline
from gradient_gym.data.preprocessing.sft import SFTPreprocessor
from gradient_gym.pipeline import experiment
from gradient_gym.pipeline.preparation import inspect, prepare

PipelineInputs = tuple[Recipe, EffectiveProfile, list[Row]]


class Tokenizer:
    eos_token_id = 3
    pad_token_id = 0

    def apply_chat_template(
        self, messages: list[Row], **kwargs: object
    ) -> dict[str, list[int]]:
        return {"input_ids": [1, 2, 3, 4], "assistant_masks": [0, 1, 1, 0]}

    def decode(self, ids: list[int]) -> str:
        return "reply"

    def convert_ids_to_tokens(self, ids: list[int]) -> list[str]:
        return list(map(str, ids))


@pytest.fixture
def inputs(monkeypatch: pytest.MonkeyPatch) -> PipelineInputs:
    recipe = load_recipe(Path("configs/experiments/mbpp-sft.yaml"))
    tool = {
        "type": "function",
        "function": {
            "name": "run_python",
            "description": "test",
            "parameters": {"properties": {"code": {"type": "string"}}},
        },
    }
    rows = [
        {
            "task_id": i,
            "tools": [tool],
            "messages": [
                {"role": "user", "content": str(i)},
                {"role": "assistant", "content": "reply"},
            ],
        }
        for i in range(10)
    ]

    def info(_client: object, name: str, **kwargs: object) -> SimpleNamespace:
        return SimpleNamespace(sha="pinned-" + name)

    def dataset(name: str, *args: object, **kwargs: object) -> list[Row]:
        assert kwargs["revision"] == "pinned-" + name
        if name == recipe.data.dataset:
            return rows
        return [
            {
                "task_id": i,
                "text": str(i),
                "test_list": ["test"],
                "test_setup_code": "",
                "code": "teacher",
            }
            for i in range(10)
        ]

    monkeypatch.setattr("huggingface_hub.HfApi.model_info", info)
    monkeypatch.setattr("huggingface_hub.HfApi.dataset_info", info)
    monkeypatch.setattr("datasets.load_dataset", dataset)
    monkeypatch.setattr(
        "transformers.AutoTokenizer.from_pretrained", lambda *a, **kw: Tokenizer()
    )
    monkeypatch.setattr(
        "trl.chat_template_utils.get_training_chat_template",
        lambda *a, **kw: "template",
    )
    return recipe, resolve_profile(recipe, "development"), rows


def test_preparation_contract(tmp_path: Path, inputs: PipelineInputs) -> None:
    recipe, profile, rows = inputs
    report = prepare(tmp_path, recipe, profile)
    payload = read(file(tmp_path, "prepared.json"))
    resolved = read(file(tmp_path, "resolved.json"))
    assert resolved["model"]["revision"] == "pinned-" + recipe.model.name
    assert report["assignments"] == {
        "validation": [7],
        "test": [],
        "train": [3, 2, 8, 5, 6, 9, 4, 0, 1],
    }
    assert report["source_hash"] == digest(rows)
    assert payload["tasks"] == [
        {"task_id": 7, "text": "7", "test_list": ["test"], "test_setup_code": ""}
    ]
    assert (
        report["prepared_hash"]
        == digest(payload)
        == "f527775b1ce0d7c80bafe37230ef5c4b2e0733e74baf91d4d92930055a46daec"
    )
    assert inspect(tmp_path, 1) == [
        {
            "partition": "train",
            "task_id": 1,
            "input_ids": [1, 2, 3, 4],
            "labels": [-100, 2, 3, -100],
            "truncated": False,
            "tokens": ["1", "2", "3", "4"],
            "fraction": 0.5,
        }
    ]
    save(file(tmp_path, "prepared.json"), {})
    with pytest.raises(ValueError, match="changed"):
        inspect(tmp_path, 1)


def test_stages_match_automated_run(
    inputs: PipelineInputs, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    recipe, profile, rows = inputs
    original = recipe.model_dump()
    monkeypatch.chdir(tmp_path)
    pipeline = DataPipeline(recipe, profile)
    source = pipeline.load()
    validation = pipeline.validate(source)
    splits = pipeline.split(source, validation)
    prepared = pipeline.prepare(splits, SFTPreprocessor(Tokenizer()))
    assert prepared == pipeline.run()
    assert prepared.recipe.data.revision == "pinned-" + recipe.data.dataset
    assert prepared.report["source_hash"] == digest(rows)
    assert recipe.model_dump() == original
    assert not list(tmp_path.iterdir())
    with pytest.raises(ValueError, match="splits"):
        pipeline.prepare(splits)


def test_reject_mismatched_or_changed_inputs(inputs: PipelineInputs) -> None:
    recipe, profile, rows = inputs
    pipeline = DataPipeline(recipe, profile)
    source = pipeline.load()
    other = DataPipeline(recipe, profile.model_copy(update={"attempts": 4}))
    foreign = other.load()
    with pytest.raises(ValueError, match="report"):
        pipeline.split(source, None)  # type: ignore[arg-type]  # Missing report at runtime.
    with pytest.raises(ValueError, match="splits"):
        pipeline.prepare(None)  # type: ignore[arg-type]  # Missing splits at runtime.
    with pytest.raises(ValueError, match="source"):
        pipeline.validate(foreign)
    with pytest.raises(ValueError, match="report"):
        pipeline.split(source, other.validate(foreign))
    validation = pipeline.validate(source)
    splits = pipeline.split(source, validation)
    with pytest.raises(ValueError, match="splits"):
        other.prepare(splits)
    splits.assignments["train"].reverse()
    with pytest.raises(ValueError, match="report"):
        pipeline.prepare(splits)
    rows[0]["task_id"] = 77
    with pytest.raises(ValueError, match="source"):
        pipeline.validate(source)


def test_validation_gates_before_tokenizer(
    tmp_path: Path, inputs: PipelineInputs, monkeypatch: pytest.MonkeyPatch
) -> None:
    recipe, profile, rows = inputs
    monkeypatch.setattr(
        "transformers.AutoTokenizer.from_pretrained",
        lambda *a, **kw: pytest.fail("unexpected tokenizer"),
    )
    assert prepare(tmp_path, recipe, profile, validate_only=True)["rows"] == 10
    rows[0]["messages"] = rows[7]["messages"]
    with pytest.raises(ValueError, match="crosses split"):
        DataPipeline(recipe, profile).run()
    rows[0]["messages"] = []
    with pytest.raises(ValueError, match="invalid rows"):
        prepare(tmp_path, recipe, profile)
    assert read(file(tmp_path, "split-manifest.json"))["rejected"][0]["row"] == 0
    assert not file(tmp_path, "prepared.json").exists()


def test_local_file_and_training_only(
    tmp_path: Path, inputs: PipelineInputs, monkeypatch: pytest.MonkeyPatch
) -> None:
    recipe, _, rows = inputs
    monkeypatch.chdir(tmp_path)
    Path("data").mkdir()
    Path("data/input.jsonl").write_text("\n".join(map(json.dumps, rows)))
    recipe.data.split = Split(train=1, validation=0, test=0)
    recipe.training.eval_steps = None
    profile = resolve_profile(recipe, "development")
    recipe.data.dataset = "../outside.jsonl"
    with pytest.raises(ValueError, match="under data"):
        DataPipeline(recipe, profile).load()
    recipe.data.dataset = "input.jsonl"
    stages = []
    monkeypatch.setattr("gradient_gym.models.loading.preflight", lambda *_: None)
    monkeypatch.setattr(experiment, "emit", lambda *a, **kw: None)
    monkeypatch.setattr(
        experiment, "stage", lambda path, source, name: stages.append(name)
    )
    request = {"profile": "development", "action": "run", "source": None}
    assert experiment.run_real(tmp_path, request, recipe, profile) == {
        "training_only": True
    }
    assert stages == ["training"]
    assert read(file(tmp_path, "resolved.json"))["data"]["revision"] == digest(rows)
    assert not read(file(tmp_path, "prepared.json"))["tasks"]


@pytest.mark.parametrize(
    ("mask", "decoded", "limit", "error"),
    [
        ([0, 0, 0, 0], "", 4, "end marker"),
        ([0, 1, 0, 0], "reply", 4, "end marker"),
        ([0, 1, 1, 0], "reply", 2, "max_length"),
        ([0, 1, 1, 1], "<tool_response>", 4, "leaked context"),
    ],
)
def test_invalid_supervision(
    inputs: PipelineInputs,
    monkeypatch: pytest.MonkeyPatch,
    mask: list[int],
    decoded: str,
    limit: int,
    error: str,
) -> None:
    _, _, rows = inputs
    tokenizer = Tokenizer()
    monkeypatch.setattr(
        tokenizer,
        "apply_chat_template",
        lambda *a, **kw: {"input_ids": [1, 2, 3, 4], "assistant_masks": mask},
    )
    monkeypatch.setattr(tokenizer, "decode", lambda ids: decoded)
    with pytest.raises(ValueError, match=error):
        SFTPreprocessor(tokenizer).transform(rows, limit)


def test_native_trl_label_parity(
    inputs: PipelineInputs, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Run pinned TRL dataset preparation without allocating model weights."""
    from datasets import Dataset
    from tokenizers import Tokenizer as Backend
    from tokenizers.models import WordLevel
    from tokenizers.pre_tokenizers import Whitespace
    from transformers import PreTrainedTokenizerFast
    from trl.trainer.sft_trainer import DataCollatorForLanguageModeling, SFTTrainer

    from gradient_gym.training.sft import check_parity

    recipe, profile, rows = inputs
    backend = Backend(
        WordLevel(
            {"unknown": 0, "pad": 1, "reply": 2, "end": 3, "output": 4},
            unk_token="unknown",
        )
    )
    backend.pre_tokenizer = Whitespace()
    tokenizer = PreTrainedTokenizerFast(
        tokenizer_object=backend, eos_token="end", pad_token="pad", unk_token="unknown"
    )
    template = """{% for m in messages %}{% if m.role == 'assistant' %}{% generation %}reply end{% endgeneration %}{% else %} {{ m.content }} {% endif %}{% endfor %}"""
    monkeypatch.setattr(
        "trl.chat_template_utils.get_training_chat_template", lambda *a, **kw: template
    )
    rows[0]["messages"][1:] = [
        {
            "role": "assistant",
            "tool_calls": [
                {
                    "type": "function",
                    "function": {"name": "run_python", "arguments": {"code": "x=1"}},
                }
            ],
        },
        {"role": "tool", "content": "output"},
        {"role": "assistant", "content": "reply"},
    ]
    prepared = DataPipeline(recipe, profile).run(SFTPreprocessor(tokenizer))
    assert prepared.payload["partitions"]["train"][0]["labels"] == [
        -100,
        2,
        3,
        -100,
        2,
        3,
    ]
    args = SimpleNamespace(
        dataset_num_proc=None,
        dataset_text_field="text",
        assistant_only_loss=True,
        max_length=4096,
        truncation_mode="keep_start",
        shuffle_dataset=False,
    )
    trainer = SimpleNamespace(chat_template=template, completion_only_loss=False)
    for name, raw in prepared.payload["raw"].items():
        native = SFTTrainer._prepare_dataset(
            trainer,  # type: ignore[arg-type]  # Minimal trainer double avoids loading weights.
            Dataset.from_list(raw),
            tokenizer,
            args,  # type: ignore[arg-type]  # Only preparation settings are exercised.
            False,
            None,
            name,
        )
        check_parity(
            native,
            prepared.payload["partitions"][name],
            DataCollatorForLanguageModeling(tokenizer.pad_token_id),
        )
