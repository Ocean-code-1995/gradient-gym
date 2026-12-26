"""Exercise the deployed worker with offline data, a tiny CPU layer and fake Hub I/O."""

import io
import zipfile
from types import SimpleNamespace as Obj

import pytest

from gradient_gym.artifacts import ExperimentWriter
from gradient_gym.artifacts.layout import locate
from gradient_gym.artifacts.storage import read
from gradient_gym.config.models.recipe import load_recipe
from gradient_gym.execution import worker
from gradient_gym.execution.deployment import bundle
from gradient_gym.pipeline import preparation


@pytest.mark.parametrize("interrupted", [False, True])
def test_training_worker(tmp_path, monkeypatch, interrupted):
    from pathlib import Path

    import torch
    import transformers
    import trl.chat_template_utils

    recipe = load_recipe(Path("configs/experiments/mbpp-hf.yaml"))
    recipe.model.revision = "a" * 40
    job = {
        "recipe": recipe.model_dump(),
        "stage": "training",
        "profile": "quick",
        "key": "1" * 32,
        "repo": recipe.artifacts.model.repository,
        "initial": "b" * 40,
    }
    archive, _ = bundle(job)
    with zipfile.ZipFile(io.BytesIO(archive)) as files:
        files.extract("job.json", tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GG_UPLOAD", "fake-write")
    monkeypatch.setenv("GG_EVENT_STREAM", "")
    monkeypatch.setattr(
        worker,
        "ExperimentWriter",
        lambda *a, **kw: ExperimentWriter(*a, root_dir=tmp_path, **kw),
    )
    monkeypatch.setattr(worker, "probe", lambda cfg: {"Verified placement": cfg.device})
    monkeypatch.setattr(torch.cuda, "is_available", lambda: True)
    monkeypatch.setattr(torch.cuda, "device_count", lambda: 1)
    monkeypatch.setattr(torch.cuda, "current_device", lambda: 0)
    monkeypatch.setattr(torch.cuda, "is_bf16_supported", lambda: True)
    monkeypatch.setattr(torch.cuda, "get_device_name", lambda _: "test GPU")
    monkeypatch.setattr(
        torch.cuda, "get_device_properties", lambda _: Obj(total_memory=80)
    )
    monkeypatch.setattr(transformers, "set_seed", lambda _: None)
    # Confirm CUDA was requested without needing an actual GPU in CI.
    monkeypatch.setattr(
        "gradient_gym.models.loading.check_placement", lambda model, device: None
    )
    # Redirect remote event files to the temporary mount.
    original = Path.write_text

    def mounted(path, *args, **kwargs):
        if path.parent == Path("/output"):
            path = tmp_path / path.name
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", mounted)
    receipts = []
    monkeypatch.setattr(worker, "publish", receipts.append)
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
            "task_id": i % 385,
            "tools": [tool],
            "messages": [
                {"role": "user", "content": str(i)},
                {"role": "assistant", "content": "ok"},
            ],
        }
        for i in range(1380)
    ]
    monkeypatch.setattr(preparation, "source", lambda _: rows)
    monkeypatch.setattr(preparation, "questions", lambda *_: [])
    monkeypatch.setattr(
        preparation,
        "encode",
        lambda *_: {"labels": [1], "input_ids": [1], "truncated": False},
    )
    monkeypatch.setattr(
        trl.chat_template_utils,
        "get_training_chat_template",
        lambda *a, **kw: "template",
    )
    tok = Obj(save_pretrained=lambda p: (p / "tokenizer.json").write_text("{}"))
    monkeypatch.setattr(
        transformers.AutoTokenizer, "from_pretrained", lambda *a, **kw: tok
    )

    model = torch.nn.Linear(1, 1)
    model.model = Obj(layers=[Obj(self_attn=Obj(q_proj=model))])
    model.config = Obj(use_cache=True)
    model.device = model.weight.device
    model.dtype = model.weight.dtype
    model.gradient_checkpointing_enable = lambda **kw: None

    def save(folder, **kw):
        folder.mkdir()
        (folder / "model.safetensors").write_bytes(b"test")
        (folder / "config.json").write_text("{}")

    model.save_pretrained = save
    model.to = lambda device: (
        model if str(device) == "cuda:0" else pytest.fail("expected CUDA")
    )
    loads = []

    def load(repo, **kw):
        loads.append((repo, kw["revision"]))
        return model

    monkeypatch.setattr(transformers.AutoModelForCausalLM, "from_pretrained", load)

    def trainer(**kwargs):
        assert kwargs["args"].max_steps == 10 and kwargs["args"].eval_steps == 2

        def dataset(name):
            return [{"input_ids": [1], "labels": [1]} for _ in kwargs[name]]

        def run():
            model.weight.data.add_(1)
            return Obj(global_step=10, training_loss=0.1, metrics={})

        return Obj(
            train_dataset=dataset("train_dataset"),
            eval_dataset=dataset("eval_dataset"),
            state=Obj(log_history=[{"step": 10, "eval_loss": 0.0}]),
            data_collator=lambda rows: {
                "labels": torch.ones(len(rows), 1),
                "attention_mask": torch.ones(len(rows), 1),
            },
            compute_loss=lambda *_: model.weight.sum(),
            train=run,
        )

    monkeypatch.setattr(trl, "SFTTrainer", trainer)
    monkeypatch.setattr(trl, "SFTConfig", Obj)

    def upload(**kw):
        assert kw["parent_commit"] == job["initial"]
        assert set(kw["allow_patterns"]) == {
            "config.json",
            "tokenizer.json",
            "model.safetensors",
        }
        if interrupted:
            raise TimeoutError
        return Obj(oid="c" * 40)

    hub = Obj(
        upload_folder=upload,
        model_info=lambda repo, revision, **kw: Obj(
            private=True, id=repo, sha=revision or job["initial"], siblings=[]
        ),
    )
    monkeypatch.setattr(worker, "HfApi", lambda **kw: hub)
    if interrupted:
        with pytest.raises(TimeoutError):
            worker.main()
        assert not receipts
        return
    worker.main()
    assert loads == [
        (recipe.model.name, recipe.model.revision),
        (job["repo"], "c" * 40),
    ]
    assert receipts[0]["metadata"]["training/performance.json"]["weight_update"]
    assert receipts[0]["events"][0]["stage"] == "probe"
    assert read(locate(job["key"], tmp_path) / "config/resolved.json") == job["recipe"]
