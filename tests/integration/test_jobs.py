"""No credentials, network calls or accelerators. Fake HF control plane."""

import hashlib
import io
import json
import zipfile
from pathlib import Path
from types import SimpleNamespace as Obj

import pytest
from fastapi.testclient import TestClient

from gradient_gym.api.app import build
from gradient_gym.artifacts import ExperimentReader
from gradient_gym.artifacts.layout import evaluation_dir, locate
from gradient_gym.artifacts.manifest import load_manifest
from gradient_gym.artifacts.storage import events, read, save
from gradient_gym.config.models.recipe import load_recipe
from gradient_gym.execution.providers import catalogs
from gradient_gym.pipeline.quotes import Request, review
from gradient_gym.pipeline.remote import submit_remote, sync
from gradient_gym.pipeline.remote_results import download


class Fake:
    def __init__(self):
        self.gpu = Obj(model="A100", manufacturer="Nvidia", quantity="1", vram="80 GB")
        self.machine = Obj(
            accelerator=self.gpu,
            name="a100-large",
            unit_cost_usd=0.04,
            unit_label="minute",
            availability="available",
            cpu="12",
            ram="128 GB",
            ephemeral_storage="100 GB",
        )
        self.writes = []
        self.jobs = []
        self.balance = 8.0
        self.logs = []
        self.outputs = {}
        self.files = {}
        self.lost = False

    def list_jobs_hardware(self):
        return [
            self.machine,
            Obj(
                **{
                    **vars(self.machine),
                    "name": "l4x1",
                    "accelerator": Obj(
                        **{**vars(self.gpu), "model": "L4", "vram": "24 GB"}
                    ),
                }
            ),
        ]

    def whoami(self):
        return {"name": "tester"}

    def get_credits(self, **kw):
        return Obj(balance_usd=self.balance)

    def list_jobs(self, **kw):
        return [job for job in self.jobs if job.labels == kw["labels"]]

    def auth_check(self, **kw):
        assert kw["write"]

    def model_info(self, repo, **kw):
        return Obj(
            id=repo,
            private=True,
            sha=kw.get("revision")
            if kw.get("revision") not in ("main", None)
            else "a" * 40,
            siblings=[
                Obj(
                    rfilename=n,
                    size=len(v),
                    lfs=Obj(sha256=hashlib.sha256(v).hexdigest()),
                )
                for n, v in self.files.items()
            ],
        )

    dataset_info = model_info

    def create_bucket(self, bucket, **kw):
        assert kw["private"] and not kw["exist_ok"]
        self.description = kw["description"]
        self.writes.append(bucket)

    def bucket_info(self, bucket):
        return Obj(private=True, id=bucket, description=self.description)

    def delete_bucket(self, bucket, **kw):
        self.writes.append(("delete", bucket))

    def batch_bucket_files(self, bucket, add):
        self.writes.append(add)

    def run_job(self, **kw):
        assert kw["attempts"] == 1
        self.jobs.append(
            Obj(
                id=str(len(self.jobs)),
                labels=kw["labels"],
                owner=Obj(name=kw["namespace"]),
                status=Obj(stage="RUNNING"),
                options=kw,
            )
        )
        if self.lost:
            raise TimeoutError()
        return self.jobs[-1]

    def inspect_job(self, job_id, **kw):
        return self.jobs[int(job_id)]

    def fetch_job_logs(self, **kw):
        return self.logs

    def cancel_job(self, **kw):
        self.writes.append("cancel")

    def download_bucket_files(self, bucket, files, **kw):
        save(files[0][1], self.outputs)
        files[1][1].write_text(hashlib.sha256(files[0][1].read_bytes()).hexdigest())

    def hf_hub_download(self, filename, local_dir, **kw):
        path = Path(local_dir) / filename
        path.write_bytes(self.files[filename])
        return path


@pytest.fixture
def request_job(monkeypatch):
    monkeypatch.setenv("GG_HF_MODEL_TOKEN", "dummy-output")
    monkeypatch.setattr(
        "gradient_gym.execution.providers.huggingface.get_token",
        lambda: "dummy-control",
    )
    monkeypatch.setattr(
        "gradient_gym.data.loaders.mbpp.load_course_train",
        lambda revision: {"task_id": [i % 385 for i in range(1380)]},
    )
    cfg = load_recipe(Path("configs/experiments/mbpp-hf.yaml"))
    cfg.artifacts.model.repository = "tester/private"
    return Request(recipe=cfg, stage="training")


def test_quote_and_dispatch(tmp_path, request_job):
    api = Fake()
    plan, data = review(api, tmp_path, request_job)
    assert not api.writes and not api.jobs and not list(tmp_path.iterdir())
    assert plan["exposure"] == 1.2
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        job = json.loads(archive.read("job.json"))
    assert job["training_groups"] == plan["training_groups"] == 385
    assert job["recipe"]["data"]["revision"] == "a" * 40
    assert b"dummy-output" not in data
    assert all(
        n in ("uv.lock", "pyproject.toml", "job.json", "launch.py")
        or n.startswith("src/gradient_gym/")
        and n.endswith(".py")
        for n in zipfile.ZipFile(io.BytesIO(data)).namelist()
    )
    api.machine.unit_cost_usd = 0.05
    with pytest.raises(ValueError, match="changed"):
        submit_remote(api, tmp_path, request_job, plan["approval"])
    assert not api.writes
    api.machine.unit_cost_usd = 0.04
    api.lost = True
    key = submit_remote(api, tmp_path, request_job, plan["approval"])
    path = locate(key, tmp_path)
    assert read(path / "remote.json")["job_id"] is None
    assert submit_remote(api, tmp_path, request_job, plan["approval"]) == key
    assert len(api.jobs) == 1
    assert sync(api, path, True)["cancel_pending"]
    api.jobs[0].status.stage = "CANCELED"
    assert sync(api, path)["released"]
    assert load_manifest(path).status == "cancelled"


@pytest.mark.parametrize(
    "field",
    ["balance", "missing", "stock", "vram", "multi", "budget", "stale", "permission"],
)
def test_fail_closed(tmp_path, request_job, field):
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
        api.get_credits = None
    with pytest.raises(ValueError):
        review(api, tmp_path, request_job)
    assert not api.writes and not api.jobs


@pytest.mark.parametrize("known", [True, False])
def test_backfill_and_evaluate(tmp_path, request_job, known, monkeypatch):
    api = Fake()
    from gradient_gym.config import profiles

    original = profiles.QUICK
    interval = 2 if known else 3
    changed = original.model_copy(update={"eval_steps": interval})
    monkeypatch.setattr(profiles, "QUICK", changed)
    plan, archive = review(api, tmp_path, request_job)
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        assert json.loads(z.read("job.json"))["effective"] == changed.model_dump()
    key = submit_remote(api, tmp_path, request_job, plan["approval"])
    path = locate(key, tmp_path)
    assert read(path / "config/overrides.json") == changed.overrides("training")
    monkeypatch.setattr(profiles, "QUICK", original)
    rows = []
    for step in range(1, 11):
        for metric in (
            ["loss", "eval_loss"] if step % interval == 0 or step == 10 else ["loss"]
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
    sync(api, path)
    assert len(events(path)) == 2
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
    info = sync(api, path)
    assert load_manifest(path).status == "succeeded"
    checkpoint = read(path / "checkpoints/manifest.json")
    assert not checkpoint["retained"]
    assert checkpoint["remote_reference"] == {
        "repository": info["repo"],
        "revision": "b" * 40,
    }
    assert len(events(path)) == len(rows) + 2 and len(api.jobs) == 1
    assert not (tmp_path / "downloads").exists()
    assert (download(api, path) / "config.json").read_bytes() == b"{}"
    monkeypatch.setattr(
        "gradient_gym.pipeline.quotes.course_group_count",
        lambda _: pytest.fail("Evaluation read training IDs"),
    )
    evaluation = Request(recipe=info["recipe"], stage="evaluation", source=key)
    quote, _ = review(api, tmp_path, evaluation)
    ev = submit_remote(api, tmp_path, evaluation, quote["approval"])
    assert api.jobs[-1].options["secrets"] is None
    assert all(
        v.read_only for v in api.jobs[-1].options["volumes"] if v.type == "model"
    )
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
    assert sync(api, locate(ev, tmp_path))["comparison"].startswith("[compare]")
    assert load_manifest(locate(ev, tmp_path)).status == "succeeded"
    folder = evaluation_dir(path, ev)
    meta = load_manifest(folder).metadata
    assert meta["origin"] == "course"
    assert not (folder / "attempts.parquet").exists()
    if known:
        assert meta["bootstrap_draws"] == 5000 and meta["bootstrap_seed"] == 0
    else:
        assert "bootstrap_draws" not in meta and "bootstrap_seed" not in meta


def test_api_quote(tmp_path, request_job, monkeypatch):
    api = Fake()
    monkeypatch.setattr("gradient_gym.api.jobs.client", lambda: api)
    url = "http://127.0.0.1:8765"
    client = TestClient(build(8765, tmp_path), base_url=url)
    headers = {"origin": url, "x-gg": client.get("/api/session").json()["token"]}
    resp = client.post(
        "/api/jobs/review?root=custom", json=request_job.model_dump(), headers=headers
    )
    assert resp.json() == review(api, tmp_path, request_job)[0]
    request_job.recipe.data.split.train = 0.99
    request_job.recipe.data.split.validation = 0.01
    declined = client.post(
        "/api/jobs/review?root=custom", json=request_job.model_dump(), headers=headers
    )
    assert declined.status_code == 400
    assert "4 validation" in declined.json()["detail"]
    assert not api.writes
    assert client.post("/api/jobs/start", json={}).status_code == 403
    assert "error" in catalogs({"fake": lambda: 1 / 0, "local": lambda: {}})["fake"]


def test_live_gap_recovery_after_restart(tmp_path, request_job, monkeypatch):
    api = Fake()
    plan, _ = review(api, tmp_path, request_job)
    key = submit_remote(api, tmp_path, request_job, plan["approval"])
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
        sync(api, locate(key, tmp_path))
    _, a, b = events(locate(key, tmp_path))
    assert a["loss"] == 0.25 and b["eval_loss"] == 0.0
    reader = ExperimentReader(tmp_path)
    live = reader.read_metrics(key)
    assert live["attempt"].to_pylist() == [key, key]
    assert live["stage"].to_pylist() == ["training", "validation"]
    assert live["loss"].to_pylist() == [0.25, 0.0]
    assert live["grad_norm"].to_pylist() == [None, 0.0]
    api.jobs[0].status.stage = "ERROR"
    sync(api, locate(key, tmp_path))
    assert load_manifest(locate(key, tmp_path)).status == "failed"
    assert live.equals(reader.read_metrics(key), check_metadata=True)
    assert len(api.jobs) == 1


def test_corrupt_receipt(tmp_path, request_job):
    api = Fake()
    request_job.stage = "probe"
    plan, _ = review(api, tmp_path, request_job)
    assert plan["minutes"] == 5
    path = locate(submit_remote(api, tmp_path, request_job, plan["approval"]), tmp_path)
    api.jobs[0].status.stage = "COMPLETED"
    sync(api, path)
    assert load_manifest(path).status == "failed"


def test_cli_review_and_decline(tmp_path, monkeypatch, request_job, capsys):
    import sys

    from gradient_gym.cli import jobs

    api = Fake()
    monkeypatch.setattr(jobs, "client", lambda: api)
    monkeypatch.setattr(jobs, "load_recipe", lambda _: request_job.recipe)
    monkeypatch.setattr(
        sys, "argv", ["jobs", "review", "fixture.yaml", "--output-dir", str(tmp_path)]
    )
    jobs.main()
    output = capsys.readouterr().out
    assert (
        "a100-large" in output and "exposure" in output and "dummy-output" not in output
    )
    sys.argv[1] = "start"
    monkeypatch.setattr("builtins.input", lambda _: "decline")
    with pytest.raises(SystemExit):
        jobs.main()
    assert not api.writes and not api.jobs and not list(tmp_path.iterdir())


def test_no_implicit_write_access(tmp_path, request_job, monkeypatch):
    api = Fake()
    monkeypatch.setenv("GG_HF_MODEL_TOKEN", "dummy-control")
    with pytest.raises(ValueError, match="distinct"):
        review(api, tmp_path, request_job)
    request_job.recipe.experiment.description = "hf_" + "z" * 30
    with pytest.raises(ValueError, match="secrets"):
        review(api, tmp_path, request_job)
    assert not api.writes


def test_cancel_race_and_restart(tmp_path, request_job):
    api = Fake()
    request_job.stage = "probe"
    plan, _ = review(api, tmp_path, request_job)
    key = submit_remote(api, tmp_path, request_job, plan["approval"])
    path = locate(key, tmp_path)
    assert api.jobs[0].options["secrets"] is None
    assert sync(api, path, cancel=True)["cancel_pending"]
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
    assert not sync(api, path)["cancel_pending"]
    assert load_manifest(path).status == "succeeded"
    assert sync(api, path)["state"] == "COMPLETED"
    assert len(api.jobs) == 1


@pytest.mark.parametrize("arrives", [True, False])
def test_delayed_receipt(tmp_path, request_job, monkeypatch, arrives):
    from huggingface_hub.errors import EntryNotFoundError

    api = Fake()
    request_job.stage = "probe"
    plan, _ = review(api, tmp_path, request_job)
    key = submit_remote(api, tmp_path, request_job, plan["approval"])
    path = locate(key, tmp_path)
    api.jobs[0].status.stage = "COMPLETED"

    def missing(*args, **kw):
        raise EntryNotFoundError("Still flushing")

    download_receipt = api.download_bucket_files
    api.download_bucket_files = missing
    pending = sync(api, path)
    assert pending["state"] == "Synchronizing artifacts" and pending["released"]
    assert load_manifest(path).status == "running"
    deadline = pending["receipt_deadline"]
    assert sync(api, locate(key, tmp_path), cancel=True)["receipt_deadline"] == deadline
    if arrives:
        api.download_bucket_files = download_receipt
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
    sync(api, path)
    assert load_manifest(path).status == ("succeeded" if arrives else "failed")
    assert len(api.jobs) == 1 and "cancel" not in api.writes


def test_forbid_mixed_and_cpu(request_job):
    from gradient_gym.config.models.execution import Execution

    for overrides in [
        {"device": "cpu", "require_gpu": False},
        {"training": {"provider": "local", "hardware": "a100-large", "timeout": "5m"}},
    ]:
        with pytest.raises(ValueError):
            Execution(provider="huggingface", **overrides)


@pytest.mark.parametrize(
    "problem", ["unavailable", "malformed", "duplicate", "release", "revision", "split"]
)
def test_quick_rereview_rejects_before_dispatch(
    tmp_path, request_job, monkeypatch, problem
):
    api = Fake()
    quoted, _ = review(api, tmp_path, request_job)
    revisions = []

    def load(revision):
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
        api.dataset_info = lambda *args, **kwargs: Obj(sha="b" * 40)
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
        submit_remote(api, tmp_path, request_job, quoted["approval"])
    assert "private error" not in str(error.value)
    assert revisions == [("b" if problem == "revision" else "a") * 40]
    assert not api.jobs and not api.writes and not list(tmp_path.iterdir())


@pytest.mark.parametrize("stage", ["probe", "training"])
def test_no_quick_read_for_probe_or_full_data(
    tmp_path, request_job, monkeypatch, stage
):
    monkeypatch.setattr(
        "gradient_gym.pipeline.quotes.course_group_count",
        lambda _: pytest.fail("Unexpected preflight"),
    )
    request_job.stage = stage
    if stage == "training":
        request_job.profile = "development"
        request_job.recipe.data.split.train = 1.0
        request_job.recipe.data.split.validation = 0.0
    plan, _ = review(Fake(), tmp_path, request_job)
    assert "training_groups" not in plan
