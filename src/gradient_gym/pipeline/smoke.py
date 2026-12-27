"""Offline synthetic replay for the local CLI and dashboard."""

import time
from pathlib import Path

from gradient_gym.artifacts.layout import evaluation_dir, identity
from gradient_gym.artifacts.storage import Row, digest, emit, save
from gradient_gym.config.profiles import SMOKE, EffectiveProfile
from gradient_gym.evaluation.comparison.paired import persist
from gradient_gym.execution.cancellation import check_cancel


def smoke(path: Path, effective: EffectiveProfile = SMOKE) -> Row:
    """Deterministic offline browser/CLI replay with explicit synthetic labeling."""
    assert effective.max_steps and effective.eval_steps
    info = {"profile": "smoke", "ids": [1, 2, 3], "attempts": effective.attempts}
    emit(path, "base", status="running", detail="Synthetic • no training or inference")
    for i in range(1, effective.max_steps + 1):
        check_cancel(path)
        emit(path, "training", step=i, total=effective.max_steps, loss=2 / (1 + i / 3))
        if i % effective.eval_steps == 0:
            emit(
                path,
                "training",
                step=i,
                total=effective.max_steps,
                eval_loss=2 / (1 + i / 4),
            )
        time.sleep(0.25)
    rows = [
        {
            "role": k,
            "task_id": i,
            "attempt": 0,
            "passed": n,
            "total": 4,
            "protocol": digest(info),
        }
        for k, values in [("base", [1, 3, 2]), ("sft", [3, 2, 2])]
        for i, n in enumerate(values, 1)
    ]
    persist(evaluation_dir(path, identity(path), True), rows, info)
    save(
        path / "evaluation.json", {"run": identity(path), "evaluation": identity(path)}
    )
    return {"evaluation": identity(path)}
