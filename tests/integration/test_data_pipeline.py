"""Offline preparation through the real course loader and TRL collator."""

from pathlib import Path
from types import SimpleNamespace

import pytest

from gradient_gym.artifacts.layout import file
from gradient_gym.artifacts.storage import digest, read, save
from gradient_gym.config.models.recipe import load_recipe
from gradient_gym.config.profiles import resolve_profile
from gradient_gym.pipeline.preparation import inspect, prepare


class Tokenizer:
    eos_token_id = 3
    pad_token_id = 0

    def apply_chat_template(self, messages, **kwargs):
        return {"input_ids": [1, 2, 3, 4], "assistant_masks": [0, 1, 1, 0]}

    def decode(self, ids):
        return "reply"

    def convert_ids_to_tokens(self, ids):
        return list(map(str, ids))


@pytest.fixture
def inputs(monkeypatch):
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

    def info(self, name, **kwargs):
        return SimpleNamespace(sha="pinned-" + name)

    def dataset(name, *args, **kwargs):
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


def test_preparation_contract(tmp_path, inputs):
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
