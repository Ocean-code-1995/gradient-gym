from pathlib import Path
from types import SimpleNamespace

import pytest

from gradient_gym.artifacts import ExperimentReader, ExperimentWriter
from gradient_gym.artifacts.serialization import save
from gradient_gym.artifacts.telemetry import append_sample, resources
from gradient_gym.execution.providers.contracts import JobRef
from gradient_gym.execution.providers.huggingface.jobs import Jobs
from gradient_gym.execution.resources import GPU, Memory, ResourceSample
from gradient_gym.pipeline.telemetry import collect


def test_gap_and_replay(tmp_path: Path) -> None:
    with ExperimentWriter("demo", "sample", root_dir=tmp_path) as writer:
        path = writer.path
        save(path / "remote.json", {"observed": 120, "elapsed_seconds": 20})
        for at, load in [(100, 0), (100, 0), (115, 100)]:
            append_sample(
                path,
                ResourceSample(
                    at=at,
                    replica="host",
                    cpu=10,
                    ram=Memory(used=1, total=2),
                    gpus=[
                        GPU(device="a", used=4, total=5, utilization=load),
                        GPU(device="b", used=2, total=3, utilization=100),
                    ],
                ),
            )
        assert len(resources(path)["samples"]) == 2
    reader = ExperimentReader(tmp_path)
    result = reader.read_resources(writer.run_id, 5)
    assert len(result["samples"]) == 1
    stats = result["summary"]["hosts"]["host"]
    assert stats["gap_s"] == 10
    assert stats["devices"]["a"]["idle_s"] == 5
    assert stats["devices"]["a"]["mean_gpu"] == 50
    assert stats["devices"]["b"]["mean_gpu"] == 100
    assert reader.verify(writer.run_id) == []
    (path / "telemetry/summary.json").write_text("{}")
    assert "telemetry/summary.json" in reader.verify(writer.run_id)


def test_provider_payload() -> None:
    with pytest.raises(ValueError):
        Memory(used=1, total=0)
    data = {
        "memory_used_bytes": 5,
        "memory_total_bytes": 10,
        "cpu_usage_pct": 0,
        "token": "secret",
    }
    jobs = Jobs(SimpleNamespace(fetch_job_metrics=lambda **kw: [data]))
    point = jobs.sample(JobRef("acct", "key", "job"))
    assert point and point.cpu == 0 and "secret" not in point.model_dump_json()


def test_exclusive_and_failed_sampler(tmp_path: Path) -> None:
    import fcntl

    with ExperimentWriter("demo", "run", root_dir=tmp_path) as writer:
        path = writer.path
        ref = JobRef("a", writer.run_id, "job")
        save(
            path / "remote.json",
            {
                "account": "a",
                "key": ref.key,
                "job_id": "job",
                "state": "RUNNING",
                "released": False,
            },
        )

        class Offline:
            calls = 0

            def sample(self, ref: JobRef) -> ResourceSample:
                self.calls += 1
                raise TimeoutError()

        offline = Offline()
        with (path / ".live/resources.lock").open("a") as lease:
            fcntl.flock(lease, fcntl.LOCK_EX)
            collect(path, ref, offline)
            assert offline.calls == 0
        collect(path, ref, offline)
        assert offline.calls == 1
        assert not resources(path)["samples"]
    assert ExperimentReader(tmp_path).verify(writer.run_id) == []


def test_late_sample_discarded(tmp_path: Path) -> None:
    with ExperimentWriter("demo", "run", root_dir=tmp_path) as writer:
        path = writer.path
        ref = JobRef("a", writer.run_id, "job")
        state = {
            "account": "a",
            "key": ref.key,
            "job_id": "job",
            "state": "RUNNING",
            "released": False,
        }
        save(path / "remote.json", state)

        class Collector:
            def sample(self, ref: JobRef) -> ResourceSample:
                save(path / "remote.json", {**state, "released": True})
                return ResourceSample(
                    at=1, replica="a", cpu=0, ram=Memory(used=0, total=1), gpus=[]
                )

        collect(path, ref, Collector())
        assert not resources(path)["samples"]
