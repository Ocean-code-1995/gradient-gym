"""No credentials, network calls or accelerators. Fake HF control plane."""

import hashlib
import io
import json
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace as Obj
from typing import Literal, Never
from unittest.mock import Mock

import pytest
from fake_jobs import Fake
from fake_jobs import request_job as request_job
from fastapi.testclient import TestClient

from gradient_gym.api.app import build
from gradient_gym.artifacts import ExperimentReader
from gradient_gym.artifacts.layout import evaluation_dir, locate
from gradient_gym.artifacts.manifest import load_manifest
from gradient_gym.artifacts.storage import Row, events, read, save
from gradient_gym.execution.providers import catalogs
from gradient_gym.pipeline.job_diagnostics import DiagnosticTail
from gradient_gym.pipeline.quotes import Request, review
from gradient_gym.pipeline.remote import submit_remote, sync
from gradient_gym.pipeline.remote_results import download


def test_diagnostic_tail() -> None:
    tail = DiagnosticTail()
    for line in (
        "hf_secret",
        "GG_EVENT {",
        "<script>",
        "GG_SETUP ready hf_secret",
        "x" * 5000,
    ):
        tail.observe(line, "a")
    assert not tail.entries
    event = {
        "version": 1,
        "id": 1,
        "stage": "training",
        "time": "2026-01-01T01:00:00+00:00",
        "kind": "weight_loading_failed",
        "run_id": "a",
        "detail": "hf_secret",
    }
    line = "GG_EVENT " + json.dumps(event)
    tail.observe(line, "b")
    assert not tail.entries
    for _ in range(501):
        tail.observe(line, "a")
    assert len(tail.entries) == 500 and tail.truncated
    assert tail.entries[-1]["level"] == "error"
    assert "hf_secret" not in str(tail.snapshot())


def test_scheduling_and_setup(tmp_path: Path, request_job: Request) -> None:
    api = Fake()
    plan, _ = review(api.services, tmp_path, request_job)
    key = submit_remote(api.services, tmp_path, request_job, plan["approval"])
    path = locate(key, tmp_path)
    job = api.jobs[0]
    job.created_at = datetime.fromtimestamp(1000, UTC)
    job.status = Obj(
        stage="SCHEDULING",
        message="Waiting for requested hardware to become available. private-text",
    )
    queued = sync(api.services, path)
    assert queued["reason"] == "hardware_pending"
    assert queued["submitted_at"] == 1000
    assert "private-text" not in str(queued)
    job.status.message = "other"
    assert "reason" not in sync(api.services, path)
    job.status.stage = "RUNNING"
    job.started_at = datetime.fromtimestamp(1203, UTC)
    job.finished_at = None
    api.logs = ["GG_SETUP started", "GG_SETUP ready"]
    tail = DiagnosticTail()
    running = sync(api.services, path, diagnostics=tail)
    assert len(tail.entries) == 2 and "diagnostics" not in running
    assert running["started_at"] - running["submitted_at"] == 203
    assert running["environment"] == "ready"
    assert running["events_synced_at"] and not running["events_degraded"]
    assert len(api.jobs) == 1


def test_quote_and_dispatch(tmp_path: Path, request_job: Request) -> None:
    api = Fake()
    plan, data = review(api.services, tmp_path, request_job)
    assert not api.writes and not api.jobs and not list(tmp_path.iterdir())
    assert plan["exposure"] == 1.2
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        job = json.loads(archive.read("job.json"))
    assert job["training_groups"] == plan["training_groups"] == 385
    assert job["recipe"]["data"]["revision"] == "a" * 40
    assert b"hf_dummyoutput" not in data
    assert all(
        n in ("uv.lock", "pyproject.toml", "job.json", "launch.py")
        or n.startswith("src/gradient_gym/")
        and n.endswith(".py")
        for n in zipfile.ZipFile(io.BytesIO(data)).namelist()
    )
    api.machine.unit_cost_usd = 0.05
    with pytest.raises(ValueError, match="changed"):
        submit_remote(api.services, tmp_path, request_job, plan["approval"])
    assert not api.writes
    api.machine.unit_cost_usd = 0.04
    api.lost = True
    key = submit_remote(api.services, tmp_path, request_job, plan["approval"])
    path = locate(key, tmp_path)
    assert read(path / "remote.json")["job_id"] is None
    assert submit_remote(api.services, tmp_path, request_job, plan["approval"]) == key
    assert len(api.jobs) == 1
    assert sync(api.services, path, True)["cancel_pending"]
    api.jobs[0].status.stage = "CANCELED"
    assert sync(api.services, path)["released"]
    assert load_manifest(path).status == "cancelled"
    from gradient_gym.pipeline.remote import archived_diagnostics

    api.logs = ["GG_SETUP ready"]
    assert len(archived_diagnostics(api.services, path)["entries"]) == 1
    api.jobs[0].owner.name = "foreign"
    assert archived_diagnostics(api.services, path)["unavailable"]


@pytest.mark.parametrize(
    "field",
    ["balance", "missing", "stock", "vram", "multi", "budget", "stale", "permission"],
)
def test_fail_closed(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, request_job: Request, field: str
) -> None:
    api = Fake()
    if field == "balance":
        api.balance = 0
    if field == "missing":
        api.machine.unit_cost_usd = None
    if field == "stock":
        api.machine.availability = "not_available"
    if field == "vram":
        api.gpu.vram = None
    if field == "multi":
        api.gpu.quantity = "2"
    if field == "budget":
        api.machine.unit_cost_usd = 0.5
    if field == "stale":
        request_job.issued -= 400
    if field == "permission":
        monkeypatch.setattr(api, "get_credits", None)
    with pytest.raises(ValueError):
        review(api.services, tmp_path, request_job)
    assert not api.writes and not api.jobs


@pytest.mark.parametrize(
    ("known", "lora"), [(True, False), (False, False), (True, True)]
)
def test_backfill_and_evaluate(
    tmp_path: Path,
    request_job: Request,
    known: bool,
    monkeypatch: pytest.MonkeyPatch,
    lora: bool,
) -> None:
    api = Fake()
    if lora:
        from gradient_gym.config.models.lora import LoRA, Targets
        from gradient_gym.selection.lora import resolve

        cfg = request_job.recipe
        cfg.model.revision = "a" * 40
        target = "model.layers.0.self_attn.q_proj"
        policy = LoRA(
            strategy="lora",
            rank=4,
            alpha=8,
            dropout=0.0,
            targets=Targets(paths=[target]),
        )
        report = resolve(
            cfg.model.name,
            cfg.model.revision,
            [
                {
                    "name": target + ".weight",
                    "shape": [16, 16],
                    "family": "q_proj",
                    "count": 256,
                }
            ],
            policy,
        )
        policy.fingerprint = report["fingerprint"]
        cfg.training.selection = policy
        monkeypatch.setattr(
            "gradient_gym.pipeline.lora_preview.preview", lambda *_: report
        )
    from gradient_gym.config import profiles

    original = profiles.QUICK
    interval = 2 if known else 3
    changed = original.model_copy(update={"eval_steps": interval})
    monkeypatch.setattr(profiles, "QUICK", changed)
    plan, archive = review(api.services, tmp_path, request_job)
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        assert json.loads(z.read("job.json"))["effective"] == changed.model_dump()
    key = submit_remote(api.services, tmp_path, request_job, plan["approval"])
    path = locate(key, tmp_path)
    assert read(path / "config/overrides.json") == changed.overrides("training")
    monkeypatch.setattr(profiles, "QUICK", original)
    rows: list[Row] = []
    for step in range(11):
        for metric in (
            ["eval_loss"]
            if step == 0
            else ["loss", "eval_loss"]
            if step % interval == 0 or step == 10
            else ["loss"]
        ):
            rows.append(
                {
                    "id": len(rows) + 1,
                    "version": 1,
                    "stage": "training",
                    "run_id": key,
                    "step": step,
                    metric: 0.0,
                    "time": "2026-01-02T00:00:00Z",
                }
            )
    api.logs = ["GG_EVENT invalid"] + [
        "GG_EVENT " + json.dumps(rows[i]) for i in [2, 0, 0]
    ]
    sync(api.services, path)
    assert len(events(path)) == 3
    assert events(path)[-1]["kind"] == "provider_running"
    api.logs = []
    api.jobs[0].status.stage = "COMPLETED"
    api.files = {"model.safetensors": b"weights", "config.json": b"{}"}
    api.outputs = {
        "version": 1,
        "stage": request_job.stage,
        "key": key,
        "events": rows,
        "effective": plan["effective"],
        "probe": {"Verified placement": "cuda:0"},
        "revision": "b" * 40,
        "files": {n: hashlib.sha256(v).hexdigest() for n, v in api.files.items()},
        "metadata": {
            n: {}
            for n in [
                "training/performance.json",
                "training/parameters.json",
                "data/split.json",
                "data/quality.json",
                "data/fingerprints.json",
                "data/dataset.json",
            ]
        },
    }
    api.outputs["metadata"]["training/performance.json"] = {
        "weight_update": True,
        "steps": 10,
        "seconds": 60,
        "parameters": 1700000000,
    }
    if lora:
        api.files["tokenizer.json"] = b"{}"
        api.outputs["files"]["tokenizer.json"] = hashlib.sha256(b"{}").hexdigest()
        files = {
            "adapter_model.safetensors": b"factor",
            "adapter_config.json": json.dumps(
                {
                    "base_model_name_or_path": cfg.model.name,
                    "revision": cfg.model.revision,
                    "r": 4,
                    "lora_alpha": 8,
                    "target_modules": [target],
                }
            ).encode(),
        }
        api.files.update({"adapter/" + k: v for k, v in files.items()})
        report.update(
            adapter_bytes=sum(map(len, files.values())),
            files={k: hashlib.sha256(v).hexdigest() for k, v in files.items()},
        )
        api.outputs["metadata"]["training/adapter.json"] = report
        api.outputs["metadata"]["training/parameters.json"] = {
            "trainable_count": 128,
            "trainable": [
                f"base_model.model.{target}.lora_{factor}.default.weight"
                for factor in "AB"
            ],
            "changed_samples": 1,
            "frozen_checked": 1,
        }
    info = sync(api.services, path)
    assert load_manifest(path).status == "succeeded"
    checkpoint = read(path / "checkpoints/manifest.json")
    assert not checkpoint["retained"]
    assert checkpoint["remote_reference"] == {
        "repository": info["repo"],
        "revision": "b" * 40,
    }
    assert len(events(path)) == len(rows) + 4 and len(api.jobs) == 1
    assert not (tmp_path / "downloads").exists()
    assert (download(api.services, path) / "config.json").read_bytes() == b"{}"
    monkeypatch.setattr(
        "gradient_gym.pipeline.quotes.course_group_count",
        lambda _: pytest.fail("Evaluation read training IDs"),
    )
    if lora:
        assert (
            download(api.services, path, adapter=True) / "adapter_model.safetensors"
        ).read_bytes() == b"factor"
    evaluation = Request(recipe=info["recipe"], stage="evaluation", source=key)
    quote, _ = review(api.services, tmp_path, evaluation)
    with pytest.raises(ValueError, match="Review again"):
        submit_remote(api.services, tmp_path, evaluation, plan["approval"])
    assert len(api.jobs) == 1
    ev = submit_remote(api.services, tmp_path, evaluation, quote["approval"])
    assert api.jobs[-1].options["secrets"] is None
    assert all(
        v.read_only for v in api.jobs[-1].options["volumes"] if v.type == "model"
    )
    if known:
        api.logs = [
            "[eval] /models/base: 25/771, running mean 0.0000",
            "[eval] /models/base: 25/771, running mean 0.9999",
            "[eval] /models/base: 1/771, running mean 0.5000",
            "[eval] /models/sft: server up, evaluating 771 problems",
            "[eval] /models/sft: 50/771, running mean 0.2500",
        ]
        for _ in range(2):
            assert "scores" not in sync(api.services, locate(ev, tmp_path))
        live = [
            e for e in events(locate(ev, tmp_path)) if e["stage"] == "course_progress"
        ]
        assert [e["done"] for e in live] == [25, 0, 50]
        assert live[0]["running_mean"] == 0 and all("event_id" not in e for e in live)
        assert len(api.jobs) == 2
    api.jobs[-1].status.stage = "COMPLETED"
    if not known:
        saved = locate(ev, tmp_path) / "remote.json"
        save(saved, dict(read(saved), course_sha="0" * 64))
    api.outputs = {
        "version": 1,
        "stage": evaluation.stage,
        "key": ev,
        "events": [],
        "command": [
            "uv",
            "run",
            "--no-project",
            "evaluate.py",
            "--models",
            "/models/base",
            "/models/sft",
            "--tokenizer",
            "/models/base",
            "--num-problems",
            "257",
            "--num-samples",
            "3",
        ],
        "logs": [
            "[eval] RESULT /models/base: mean fraction of hidden tests passed = 0.5000",
            "[eval] RESULT /models/sft: mean fraction of hidden tests passed = 0.5000",
            "[compare] /models/sft - /models/base: +0.0 problems better/worse/tied 1/2/254",
        ],
    }
    assert sync(api.services, locate(ev, tmp_path))["comparison"].startswith(
        "[compare]"
    )
    assert load_manifest(locate(ev, tmp_path)).status == "succeeded"
    folder = evaluation_dir(path, ev)
    meta = load_manifest(folder).metadata
    assert meta["origin"] == "course"
    assert not (folder / "attempts.parquet").exists()
    if known:
        assert meta["bootstrap_draws"] == 5000 and meta["bootstrap_seed"] == 0
    else:
        assert "bootstrap_draws" not in meta and "bootstrap_seed" not in meta


def test_api_quote(
    tmp_path: Path, request_job: Request, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = Fake()
    monkeypatch.setattr("gradient_gym.api.jobs.client", lambda: api.services)
    url = "http://127.0.0.1:8765"
    client = TestClient(build(8765, tmp_path), base_url=url)
    headers = {"origin": url, "x-gg": client.get("/api/session").json()["token"]}
    resp = client.post(
        "/api/jobs/review?root=custom", json=request_job.model_dump(), headers=headers
    )
    assert resp.json() == review(api.services, tmp_path, request_job)[0]
    request_job.recipe.data.split.train = 0.99
    request_job.recipe.data.split.validation = 0.01
    declined = client.post(
        "/api/jobs/review?root=custom", json=request_job.model_dump(), headers=headers
    )
    assert declined.status_code == 400
    assert "4 validation" in declined.json()["detail"]
    assert not api.writes
    assert client.post("/api/jobs/start", json={}).status_code == 403
    assert (
        "error"
        in catalogs({"fake": Mock(side_effect=ZeroDivisionError), "local": lambda: {}})[
            "fake"
        ]
    )


def test_live_gap_recovery_after_restart(
    tmp_path: Path, request_job: Request, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = Fake()
    plan, _ = review(api.services, tmp_path, request_job)
    key = submit_remote(api.services, tmp_path, request_job, plan["approval"])
    point = {
        "version": 1,
        "stage": "training",
        "step": 2,
        "run_id": key,
        "time": "2026-01-01T00:00:00Z",
    }
    first = {**point, "id": 1, "loss": 0.25}
    second = {**point, "id": 2, "eval_loss": 0.0, "grad_norm": 0.0}
    api.logs = ["GG_EVENT " + json.dumps(second)]
    monkeypatch.setattr(
        "gradient_gym.pipeline.remote_results.backfill", lambda *_: [first]
    )
    for _ in range(2):
        sync(api.services, locate(key, tmp_path))
    _, a, b, running = events(locate(key, tmp_path))
    assert running["kind"] == "provider_running"
    assert a["loss"] == 0.25 and b["eval_loss"] == 0.0
    reader = ExperimentReader(tmp_path)
    live = reader.read_metrics(key)
    assert live["attempt"].to_pylist() == [key, key]
    assert live["stage"].to_pylist() == ["training", "validation"]
    assert live["loss"].to_pylist() == [0.25, 0.0]
    assert live["grad_norm"].to_pylist() == [None, 0.0]
    for index, kind in enumerate(
        ["weight_sampling_failed", "gradient_preflight_failed"], start=3
    ):
        api.logs.append(
            "GG_EVENT "
            + json.dumps(
                {
                    **point,
                    "step": None,
                    "id": index,
                    "kind": kind,
                    "severity": "error",
                    "detail": "do not surface",
                }
            )
        )
    api.jobs[0].status.stage = "ERROR"
    sync(api.services, locate(key, tmp_path))
    assert load_manifest(locate(key, tmp_path)).status == "failed"
    assert (
        events(locate(key, tmp_path))[-1]["error"]
        == "HF job ERROR during weight sampling; inspect provider logs"
    )
    assert live.equals(reader.read_metrics(key), check_metadata=True)
    assert len(api.jobs) == 1


def test_corrupt_receipt(tmp_path: Path, request_job: Request) -> None:
    api = Fake()
    request_job.stage = "probe"
    plan, _ = review(api.services, tmp_path, request_job)
    assert plan["minutes"] == 5
    path = locate(
        submit_remote(api.services, tmp_path, request_job, plan["approval"]), tmp_path
    )
    api.jobs[0].status.stage = "COMPLETED"
    sync(api.services, path)
    assert load_manifest(path).status == "failed"


def test_cli_review_and_decline(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    request_job: Request,
    capsys: pytest.CaptureFixture[str],
) -> None:
    import sys

    from gradient_gym.cli import jobs

    api = Fake()
    monkeypatch.setattr(jobs, "client", lambda: api.services)
    monkeypatch.setattr(jobs, "load_recipe", lambda _: request_job.recipe)
    monkeypatch.setattr(
        sys, "argv", ["jobs", "review", "fixture.yaml", "--output-dir", str(tmp_path)]
    )
    jobs.main()
    output = capsys.readouterr().out
    assert (
        "a100-large" in output
        and "exposure" in output
        and "hf_dummyoutput" not in output
    )
    sys.argv[1] = "start"
    monkeypatch.setattr("builtins.input", lambda _: "decline")
    with pytest.raises(SystemExit):
        jobs.main()
    assert not api.writes and not api.jobs and not list(tmp_path.iterdir())


def test_no_implicit_write_access(
    tmp_path: Path, request_job: Request, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = Fake()
    monkeypatch.setenv("GG_HF_MODEL_TOKEN", "hf_dummycontrol")
    with pytest.raises(ValueError, match="distinct"):
        review(api.services, tmp_path, request_job)
    request_job.recipe.experiment.description = "hf_" + "z" * 30
    with pytest.raises(ValueError, match="secrets"):
        review(api.services, tmp_path, request_job)
    assert not api.writes


def test_cancel_race_and_restart(tmp_path: Path, request_job: Request) -> None:
    api = Fake()
    request_job.stage = "probe"
    plan, _ = review(api.services, tmp_path, request_job)
    key = submit_remote(api.services, tmp_path, request_job, plan["approval"])
    path = locate(key, tmp_path)
    assert api.jobs[0].options["secrets"] is None
    assert sync(api.services, path, cancel=True)["cancel_pending"]
    api.jobs[0].status.stage = "COMPLETED"
    api.outputs = {
        "version": 1,
        "stage": request_job.stage,
        "events": [
            {
                "id": 1,
                "run_id": key,
                "stage": "probe",
                "version": 1,
                "device": "A100",
                "time": "2026-01-01T00:00:00Z",
            }
        ],
        "probe": {"Verified placement": "cuda:0"},
        "key": key,
    }
    assert not sync(api.services, path)["cancel_pending"]
    assert load_manifest(path).status == "succeeded"
    assert sync(api.services, path)["state"] == "COMPLETED"
    assert len(api.jobs) == 1


@pytest.mark.parametrize("arrives", [True, False])
def test_delayed_receipt(
    tmp_path: Path, request_job: Request, monkeypatch: pytest.MonkeyPatch, arrives: bool
) -> None:
    from huggingface_hub.errors import EntryNotFoundError

    api = Fake()
    request_job.stage = "probe"
    plan, _ = review(api.services, tmp_path, request_job)
    key = submit_remote(api.services, tmp_path, request_job, plan["approval"])
    path = locate(key, tmp_path)
    api.jobs[0].status.stage = "COMPLETED"

    def missing(*args: object, **kw: object) -> Never:
        raise EntryNotFoundError("Still flushing")

    download_receipt = api.download_bucket_files
    monkeypatch.setattr(api, "download_bucket_files", missing)
    pending = sync(api.services, path)
    assert pending["state"] == "Synchronizing artifacts" and pending["released"]
    assert load_manifest(path).status == "running"
    deadline = pending["receipt_deadline"]
    assert (
        sync(api.services, locate(key, tmp_path), cancel=True)["receipt_deadline"]
        == deadline
    )
    if arrives:
        monkeypatch.setattr(api, "download_bucket_files", download_receipt)
        api.outputs = {
            "version": 1,
            "stage": request_job.stage,
            "key": key,
            "probe": {"Verified placement": "cuda:0"},
            "events": [
                {
                    "id": 1,
                    "version": 1,
                    "stage": "probe",
                    "run_id": key,
                    "time": "2026-01-01T00:00:00Z",
                }
            ],
        }
    else:
        monkeypatch.setattr("gradient_gym.pipeline.remote.time.time", lambda: deadline)
    sync(api.services, path)
    assert load_manifest(path).status == ("succeeded" if arrives else "failed")
    assert len(api.jobs) == 1 and "cancel" not in api.writes


def test_forbid_mixed_and_cpu(request_job: Request) -> None:
    from gradient_gym.config.models.execution import Execution

    cases: list[Row] = [
        {"device": "cpu", "require_gpu": False},
        {"training": {"provider": "local", "hardware": "a100-large", "timeout": "5m"}},
    ]
    for overrides in cases:
        with pytest.raises(ValueError):
            Execution(provider="huggingface", **overrides)


@pytest.mark.parametrize(
    "problem", ["unavailable", "malformed", "duplicate", "release", "revision", "split"]
)
def test_quick_rereview_rejects_before_dispatch(
    tmp_path: Path, request_job: Request, monkeypatch: pytest.MonkeyPatch, problem: str
) -> None:
    api = Fake()
    quoted, _ = review(api.services, tmp_path, request_job)
    revisions = []

    def load(revision: str) -> dict[str, list[int | None]]:
        revisions.append(revision)
        if problem == "unavailable":
            raise OSError("private error details")
        if problem == "malformed":
            return {"task_id": [True, None]}
        if problem == "duplicate":
            return {"task_id": [i % 24 for i in range(1380)]}
        return {
            "task_id": [i % 385 for i in range(1379 if problem == "release" else 1380)]
        }

    monkeypatch.setattr("gradient_gym.data.loaders.mbpp.load_course_train", load)
    if problem == "revision":
        monkeypatch.setattr(
            api, "dataset_info", lambda *args, **kwargs: Obj(sha="b" * 40)
        )
    if problem == "split":
        request_job.recipe.data.split.train = 0.99
        request_job.recipe.data.split.validation = 0.01
    reason = {
        "unavailable": "Cannot verify",
        "malformed": "Invalid course",
        "duplicate": "dataset changed",
        "release": "dataset changed",
        "revision": "Quote or inputs changed",
        "split": "4 validation",
    }[problem]
    with pytest.raises(ValueError, match=reason) as error:
        submit_remote(api.services, tmp_path, request_job, quoted["approval"])
    assert "private error" not in str(error.value)
    assert revisions == [("b" if problem == "revision" else "a") * 40]
    assert not api.jobs and not api.writes and not list(tmp_path.iterdir())


@pytest.mark.parametrize("stage", ["probe", "training"])
def test_no_quick_read_for_probe_or_full_data(
    tmp_path: Path,
    request_job: Request,
    monkeypatch: pytest.MonkeyPatch,
    stage: Literal["probe", "training"],
) -> None:
    monkeypatch.setattr(
        "gradient_gym.pipeline.quotes.course_group_count",
        lambda _: pytest.fail("Unexpected preflight"),
    )
    request_job.stage = stage
    if stage == "training":
        request_job.profile = "development"
        request_job.recipe.data.split.train = 1.0
        request_job.recipe.data.split.validation = 0.0
    plan, _ = review(Fake().services, tmp_path, request_job)
    assert "training_groups" not in plan


@pytest.mark.parametrize("model", ["Qwen/Qwen3-0.6B", "Qwen/Qwen3-1.7B"])
@pytest.mark.parametrize("optim", ["adafactor", "adamw_torch"])
@pytest.mark.parametrize("profile", ["quick", "development"])
def test_custom_jobs(
    tmp_path: Path, request_job: Request, model: str, optim: str, profile: str
) -> None:
    from gradient_gym.pipeline.builder import preview

    api = Fake()
    cfg = request_job.recipe.model_dump()
    cfg["model"]["name"] = model
    cfg["training"]["optimizer"] = optim
    req = Request.model_validate(
        {**request_job.model_dump(), "recipe": cfg, "profile": profile}
    )
    assert not preview(req.recipe, req.profile)["issues"]["training"]
    plan, _ = review(api.services, tmp_path, req)
    assert plan["recipe"]["training"]["optimizer"] == optim
    if model.endswith("0.6B"):
        req.stage = "evaluation"
        with pytest.raises(ValueError, match="baseline"):
            review(api.services, tmp_path, req)
    assert not api.jobs and not api.writes


def test_personal_destinations(
    monkeypatch: pytest.MonkeyPatch, request_job: Request
) -> None:
    from gradient_gym.execution.providers.huggingface.hub import Hub

    api = Fake()
    monkeypatch.setattr(
        api,
        "list_models",
        lambda **kw: [
            Obj(id=name, private=True, siblings=files)
            for name, files in [
                ("tester/new", []),
                ("tester/old", [Obj(rfilename="weights")]),
                ("other/secret", []),
            ]
        ],
        raising=False,
    )
    hub = Hub(api)
    assert hub.destinations()["items"] == [
        {"repo": "tester/new", "status": "empty"},
        {"repo": "tester/old", "status": "occupied"},
    ]
    with pytest.raises(ValueError, match="personal"):
        hub.destinations("other/secret")
    assert hub.destinations("tester/new")["revision"]
    assert not api.writes


def test_remote_local_files_blocked_before_discovery(
    tmp_path: Path, request_job: Request
) -> None:
    from gradient_gym.pipeline.builder import preview

    request_job.recipe.data.dataset = "private.jsonl"
    issues = preview(request_job.recipe, "quick")["issues"]["training"]
    assert issues[0]["code"] == "dataset"
    with pytest.raises(ValueError, match="cannot read local JSONL"):
        review(Fake().services, tmp_path, request_job)
