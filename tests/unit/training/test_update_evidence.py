"""Exercise applied-step filtering and the verified Full/Spectrum join."""

from pathlib import Path
from types import SimpleNamespace

import torch

from gradient_gym.artifacts import ExperimentReader, ExperimentWriter
from gradient_gym.artifacts.storage import Row, digest, save
from gradient_gym.config.models.diagnostics import DiagnosticsConfig
from gradient_gym.pipeline.optimization import spectrum
from gradient_gym.selection.policies import Policy, resolve
from gradient_gym.training.diagnostics.monitor import GradientMonitor


def test_skipped(tmp_path: Path) -> None:
    writer = ExperimentWriter("updates", root_dir=tmp_path)
    monitor = GradientMonitor(
        writer, DiagnosticsConfig(mode="custom", measurements=["update_rms"])
    )
    model = torch.nn.Linear(1, 1, bias=False)
    with torch.no_grad():
        model.weight.zero_()
    for i in range(2):
        monitor.before(model, SimpleNamespace(global_step=i, max_steps=2))
        with torch.no_grad():
            model.weight.add_(1)
        monitor.after()
        monitor.commit(i + 1, i == 0)
        monitor.commit(i + 1, False)
    monitor.close()
    frames = ExperimentReader(tmp_path).optimization(writer.run_id)["frames"]
    assert [f["step"] for f in frames] == [0, 2]
    r = frames[1]["rows"][0]
    assert r["update_rms"] == 1 and "rms" not in r and "relative_change" not in r


def test_overlay(tmp_path: Path) -> None:
    identity = {"inventory": "test", "model": "qwen", "revision": "a" * 40}
    key = digest(identity)
    modules = [
        {
            "name": f"q{i}",
            "family": "q",
            "shape": [2, 2],
            "count": 4,
            "rank": i + 1,
            "snr": 4 - i,
        }
        for i in range(4)
    ]
    save(
        tmp_path / "analyses" / f"{key}.json",
        {
            "id": key,
            "identity": identity,
            "modules": modules,
            "checksum": digest(modules),
        },
    )
    mask = resolve(
        tmp_path, Policy(strategy="spectrum", analysis_id=key, top_percent=25), True
    )
    writer = ExperimentWriter("full", root_dir=tmp_path)
    writer.log_optimization(
        {
            "run_id": writer.run_id,
            "step": 1,
            "total": 1,
            "elapsed": 0.0,
            "interval": 10,
            "rows": [
                {
                    "name": f"q{i}",
                    "shape": [2, 2],
                    "status": "measured",
                    "rms": float(i),
                }
                for i in range(4)
            ],
        }
    )
    writer.finish("succeeded")
    training = {
        "batch": 1,
        "scheduler": "constant",
        "epochs": 1,
        "learning_rate": 0.01,
        "optimizer": "adamw",
        "method": "sft",
    }
    config = {"model": {"name": "qwen", "revision": "a" * 40}, "seed": 42}
    arms: list[Row] = [
        {
            "run_id": writer.run_id,
            "config": {**config, "training": {**training, "selection": s}},
            "series": [{"loss": 0, "step": 1}],
        }
        for s in [
            {"strategy": "full"},
            {**mask["policy"], "mask": mask["mask"], "id": mask["id"]},
        ]
    ]
    checks: Row = dict.fromkeys(["objective", "dataset", "split"], True)
    evidence = spectrum(tmp_path, arms, checks)
    assert evidence and evidence["groups"]["q"]["rho"] == -1
    swapped = spectrum(tmp_path, arms[::-1], checks)
    assert swapped and swapped["role"] == 1
    arms[1]["config"]["training"]["selection"]["mask"] = "wrong"
    assert spectrum(tmp_path, arms, checks) is None
