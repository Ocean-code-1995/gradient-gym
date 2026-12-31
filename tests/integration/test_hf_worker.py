"""Exercise the deployed worker with offline data, a tiny CPU layer and fake Hub I/O."""

import io
import sys
import zipfile
from collections.abc import Iterable
from pathlib import Path
from types import SimpleNamespace as Obj

import pytest

from gradient_gym.artifacts import ExperimentWriter
from gradient_gym.artifacts.layout import locate
from gradient_gym.artifacts.storage import Row, events, read
from gradient_gym.artifacts.storage import save as save_json
from gradient_gym.config.models.recipe import Recipe, load_recipe
from gradient_gym.config.profiles import QUICK
from gradient_gym.data.contracts import ResolvedSource
from gradient_gym.data.loaders import mbpp
from gradient_gym.data.preprocessing import sft
from gradient_gym.execution import worker
from gradient_gym.execution.deployment import bundle
from gradient_gym.pipeline import preparation
from gradient_gym.pipeline import worker as local_worker


@pytest.mark.parametrize(
    ("provider", "failure"),
    [
        ("huggingface", None),
        ("huggingface", "spectrum"),
        ("huggingface", "random"),
        ("huggingface", "upload"),
        ("huggingface", "revision"),
        ("huggingface", "count"),
        ("huggingface", "missing"),
        ("local", None),
        ("local", "train_dataset"),
        ("huggingface", "eval_dataset"),
    ],
)
def test_training_worker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, provider: str, failure: str | None
) -> None:

    import torch
    import transformers
    import trl.chat_template_utils
    from transformers import (
        TrainerCallback,
        TrainerControl,
        TrainerState,
        TrainingArguments,
    )

    recipe = load_recipe(Path("configs/experiments/mbpp-hf.yaml"))
    local = load_recipe(Path("configs/experiments/mbpp-sft.yaml"))
    local.training = recipe.training
    recipe.model.revision = "a" * 40
    if failure in ("spectrum", "random"):
        from gradient_gym.artifacts.storage import digest
        from gradient_gym.config.models.recipe import SavedSelection

        recipe.model.name = "Qwen/Qwen3-0.6B"
        recipe.evaluation = None
        recipe.training.optimizer = (
            "adafactor" if failure == "random" else "adamw_torch"
        )
        mask = {
            "model": recipe.model.name,
            "revision": recipe.model.revision,
            "names": ["weight"],
            "shapes": {"weight": [1, 1]},
            "trainable": 1,
            "total": 2,
            "policy": {"strategy": failure},
            "mask": "f" * 64,
        }
        recipe.training.selection = SavedSelection.model_validate(
            {**mask, "id": digest(mask), "strategy": "saved"}
        )
    recipe.data.revision = "d" * 40
    local.model.revision = recipe.model.revision
    assert recipe.artifacts.model is not None
    job: Row = {
        "recipe": recipe.model_dump(),
        "stage": "training",
        "receipt_version": 1,
        "profile": "quick",
        "effective": QUICK.model_dump(),
        "training_groups": 384 if failure == "count" else 385,
        "key": "1" * 32,
        "repo": recipe.artifacts.model.repository,
        "initial": "b" * 40,
    }
    if failure == "missing":
        del job["training_groups"]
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
    monkeypatch.setattr("gradient_gym.artifacts.events.publication.OUTPUT", tmp_path)
    receipts: list[Row] = []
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

    def source(cfg: Recipe) -> ResolvedSource:
        cfg = cfg.model_copy(deep=True)
        if failure == "revision":
            cfg.data.revision = "e" * 40
        return ResolvedSource(cfg, rows)

    monkeypatch.setattr(mbpp, "source", source)
    monkeypatch.setattr(mbpp, "questions", lambda *_: [])
    monkeypatch.setattr(
        sft,
        "encode",
        lambda row, *_: {
            "task_id": row["task_id"],
            "labels": [1],
            "input_ids": [1],
            "truncated": False,
        },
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
    monkeypatch.setattr(
        model, "model", Obj(layers=[Obj(self_attn=Obj(q_proj=model))]), raising=False
    )
    monkeypatch.setattr(model, "config", Obj(use_cache=True), raising=False)
    monkeypatch.setattr(model, "device", model.weight.device, raising=False)
    monkeypatch.setattr(model, "dtype", model.weight.dtype, raising=False)
    monkeypatch.setattr(
        model, "gradient_checkpointing_enable", lambda **kw: None, raising=False
    )

    def save(folder: Path, **kw: object) -> None:
        folder.mkdir()
        (folder / "model.safetensors").write_bytes(b"test")
        (folder / "config.json").write_text("{}")

    monkeypatch.setattr(model, "save_pretrained", save, raising=False)
    monkeypatch.setattr(
        model,
        "to",
        lambda device: (
            model if str(device) == "cuda:0" else pytest.fail("expected CUDA")
        ),
    )
    loads = []

    def load(repo: str, **kw: object) -> torch.nn.Linear:
        loads.append((repo, kw["revision"]))
        return model

    monkeypatch.setattr(transformers.AutoModelForCausalLM, "from_pretrained", load)

    invocations = []

    def trainer(
        *,
        args: Obj,
        callbacks: list[TrainerCallback],
        train_dataset: Iterable[object],
        eval_dataset: Iterable[object],
        **kwargs: object,
    ) -> Obj:
        assert args.optim == recipe.training.optimizer
        assert args.max_steps == 10 and args.eval_steps == 2

        def dataset(name: str) -> list[dict[str, list[int]]]:
            return [
                {"input_ids": [1], "labels": [-100 if failure == name else 1]}
                for _ in (train_dataset if name == "train_dataset" else eval_dataset)
            ]

        def run() -> Obj:
            invocations.append("train")
            (callback,) = callbacks
            training_args = TrainingArguments(
                output_dir=str(tmp_path), use_cpu=True, report_to="none"
            )
            control = TrainerControl()
            assert args.eval_on_start
            callback.on_log(
                training_args,
                TrainerState(global_step=0, max_steps=10),
                control,
                logs={"eval_loss": 0.5, "eval_runtime": 0.75},
            )
            for step in range(1, 11):
                state = TrainerState(global_step=step, max_steps=10)
                callback.on_log(training_args, state, control, logs={"loss": 0.5})
                if step % 2 == 0:
                    callback.on_log(
                        training_args, state, control, logs={"eval_loss": 0.0}
                    )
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
            compute_loss=lambda *_: model(torch.ones(1, 1)).sum(),
            create_optimizer=lambda: None,
            optimizer=Obj(
                param_groups=[
                    {"params": [p for p in model.parameters() if p.requires_grad]}
                ]
            ),
            train=run,
        )

    monkeypatch.setattr(trl, "SFTTrainer", trainer)
    monkeypatch.setattr(trl, "SFTConfig", Obj)

    def upload(*, allow_patterns: list[str], **kw: object) -> Obj:
        assert kw["parent_commit"] == job["initial"]
        assert set(allow_patterns) == {
            "config.json",
            "tokenizer.json",
            "model.safetensors",
        }
        if failure == "upload":
            raise TimeoutError
        return Obj(oid="c" * 40)

    hub = Obj(
        upload_folder=upload,
        model_info=lambda repo, revision, **kw: Obj(
            private=True, id=repo, sha=revision or job["initial"], siblings=[]
        ),
    )
    monkeypatch.setattr(worker, "HfApi", lambda **kw: hub)
    if provider == "local":
        writer = ExperimentWriter("fixture", root_dir=tmp_path, key=job["key"])
        save_json(
            writer.path / "request.json",
            {"profile": "quick", "effective": QUICK.model_dump()},
        )
        preparation.prepare(writer.path, local, QUICK)
        monkeypatch.setattr(local_worker, "run_path", lambda key: locate(key, tmp_path))
        monkeypatch.setattr(sys, "argv", ["worker", job["key"], job["key"], "training"])
        launch = local_worker.main
    else:
        launch = worker.main
    if failure == "missing":
        with pytest.raises(ValueError, match="Missing reviewed"):
            launch()
        assert not invocations and not receipts and not loads
        return
    if failure in ("revision", "count"):
        with pytest.raises(ValueError, match="reviewed split"):
            launch()
        assert not invocations and not receipts and not loads
        return
    if failure in ("train_dataset", "eval_dataset"):
        with pytest.raises(ValueError, match=r"TRL labels mismatch: task \d+"):
            launch()
        path = locate(job["key"], tmp_path)
        assert not invocations and not receipts
        assert not (path / "checkpoints/final").exists()
        if provider == "local":
            assert "TRL labels mismatch" in read(path / "stage-error.json")
        return
    if failure == "upload":
        with pytest.raises(TimeoutError):
            worker.main()
        assert not receipts
        return
    launch()
    path = locate(job["key"], tmp_path)
    assert invocations == ["train"]
    assert (path / "checkpoints/final/model.safetensors").is_file()
    assert read(path / "training/performance.json")["steps"] == 10
    assert [
        (e.get("loss"), e.get("eval_loss")) for e in events(path) if e.get("step") == 2
    ] == [(0.5, None), (None, 0.0)]
    if provider == "local":
        assert loads == [(local.model.name, local.model.revision)]
        assert not receipts
        return
    assert loads == [
        (recipe.model.name, recipe.model.revision),
        (job["repo"], "c" * 40),
    ]
    from gradient_gym.execution.contracts import validate_receipt

    validate_receipt(job, receipts[0])
    if failure in ("spectrum", "random"):
        import copy

        from gradient_gym.execution.contracts import ReceiptError

        wrong = copy.deepcopy(receipts[0])
        wrong["metadata"]["training/parameters.json"]["trainable_count"] = 2
        with pytest.raises(ReceiptError, match="selection"):
            validate_receipt(job, wrong)
    assert receipts[0]["metadata"]["training/performance.json"]["weight_update"]
    kinds = [e.get("kind") for e in receipts[0]["events"]]
    assert "optimization_completed" in kinds
    assert kinds[-2:] == ["checkpoint_reload_started", "checkpoint_reload_completed"]
    assert receipts[0]["events"][0]["stage"] == "probe"
    assert [read(p) for p in sorted(tmp_path.glob("event-*.json"))] == receipts[0][
        "events"
    ]
    assert read(locate(job["key"], tmp_path) / "config/resolved.json") == job["recipe"]
