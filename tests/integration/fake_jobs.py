"""Offline HF control plane shared by dispatch and recovery tests."""

import hashlib
from pathlib import Path
from types import SimpleNamespace as Obj

import pytest

from gradient_gym.artifacts.storage import save
from gradient_gym.config.models.recipe import load_recipe
from gradient_gym.pipeline.quotes import Request


class Fake:
    @property
    def services(self):
        from gradient_gym.execution.providers.huggingface import client

        return client(self)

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
        "gradient_gym.execution.providers.huggingface.hub.get_token",
        lambda: "dummy-control",
    )
    monkeypatch.setattr(
        "gradient_gym.data.loaders.mbpp.load_course_train",
        lambda revision: {"task_id": [i % 385 for i in range(1380)]},
    )
    cfg = load_recipe(Path("configs/experiments/mbpp-hf.yaml"))
    cfg.artifacts.model.repository = "tester/private"
    return Request(recipe=cfg, stage="training")
