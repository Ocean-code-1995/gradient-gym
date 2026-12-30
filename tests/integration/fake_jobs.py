"""Offline HF control plane shared by dispatch and recovery tests."""

import hashlib
from pathlib import Path
from types import SimpleNamespace as Obj

import pytest

from gradient_gym.artifacts.storage import Row, save
from gradient_gym.config.models.recipe import load_recipe
from gradient_gym.execution.providers.contracts import Services
from gradient_gym.pipeline.quotes import Request


class Fake:
    @property
    def services(self) -> Services:
        from gradient_gym.execution.providers.huggingface import client

        return client(self)

    def __init__(self) -> None:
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
        self.writes: list[str | tuple[str, str] | list[tuple[bytes, str]]] = []
        self.jobs: list[Obj] = []
        self.balance = 8.0
        self.logs: list[str] = []
        self.outputs: Row = {}
        self.files: dict[str, bytes] = {}
        self.lost = False

    def list_jobs_hardware(self) -> list[Obj]:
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

    def whoami(self, **kw: object) -> dict[str, str]:
        return {"name": "tester"}

    def get_credits(self, **kw: object) -> Obj:
        return Obj(balance_usd=self.balance)

    def list_jobs(self, **kw: object) -> list[Obj]:
        return [job for job in self.jobs if job.labels == kw["labels"]]

    def auth_check(self, **kw: object) -> None:
        assert kw["write"]

    def model_info(self, repo: str, **kw: object) -> Obj:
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

    def create_bucket(self, bucket: str, **kw: object) -> None:
        assert kw["private"] and not kw["exist_ok"]
        self.description = kw["description"]
        self.writes.append(bucket)

    def bucket_info(self, bucket: str) -> Obj:
        return Obj(private=True, id=bucket, description=self.description)

    def delete_bucket(self, bucket: str, **kw: object) -> None:
        self.writes.append(("delete", bucket))

    def batch_bucket_files(self, bucket: str, add: list[tuple[bytes, str]]) -> None:
        self.writes.append(add)

    def run_job(self, **kw: object) -> Obj:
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

    def inspect_job(self, job_id: str, **kw: object) -> Obj:
        return self.jobs[int(job_id)]

    def fetch_job_logs(self, **kw: object) -> list[str]:
        return self.logs

    def cancel_job(self, **kw: object) -> None:
        self.writes.append("cancel")

    def download_bucket_files(
        self, bucket: str, files: list[tuple[str, Path]], **kw: object
    ) -> None:
        save(files[0][1], self.outputs)
        files[1][1].write_text(hashlib.sha256(files[0][1].read_bytes()).hexdigest())

    def hf_hub_download(self, filename: str, local_dir: Path, **kw: object) -> Path:
        path = Path(local_dir) / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(self.files[filename])
        return path


@pytest.fixture
def request_job(monkeypatch: pytest.MonkeyPatch) -> Request:
    monkeypatch.setenv("GG_HF_MODEL_TOKEN", "hf_dummyoutput")
    monkeypatch.setattr(
        "gradient_gym.execution.providers.huggingface.hub.get_token",
        lambda: "hf_dummycontrol",
    )
    monkeypatch.setattr(
        "gradient_gym.data.loaders.mbpp.load_course_train",
        lambda revision: {"task_id": [i % 385 for i in range(1380)]},
    )
    cfg = load_recipe(Path("configs/experiments/mbpp-hf.yaml"))
    assert cfg.artifacts.model is not None
    cfg.artifacts.model.repository = "tester/private"
    return Request(source=None, recipe=cfg, stage="training")
