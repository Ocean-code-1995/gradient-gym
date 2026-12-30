"""Local process boundaries; each accelerator stage gets a fresh interpreter."""

import subprocess
import sys
import time
from pathlib import Path

from gradient_gym.artifacts.layout import file, identity
from gradient_gym.artifacts.storage import emit, read
from gradient_gym.config import child_environment
from gradient_gym.execution.cancellation import check_cancel


def launch(path: Path, root: Path, key: str) -> int:
    """Detach the coordinator so a browser disconnect does not stop it."""
    with file(path, "worker.log").open("w") as log:
        proc = subprocess.Popen(
            [sys.executable, "-m", "gradient_gym.pipeline.worker", key],
            start_new_session=True,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=log,
            env={
                **child_environment(),
                "GG_HOME": str(root),
                "HF_HUB_DISABLE_IMPLICIT_TOKEN": "1",
                "TOKENIZERS_PARALLELISM": "false",
            },
        )
    return proc.pid


def stage(path: Path, source: Path, name: str) -> None:
    """Use a fresh process per stage to release accelerator allocations."""
    check_cancel(path)
    emit(path, name, status="running")
    started = time.monotonic()
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "gradient_gym.pipeline.worker",
            identity(path),
            identity(source),
            name,
        ],
        env=child_environment(),
        check=False,
    )
    check_cancel(path)
    if result.returncode:
        detail = (
            read(path / "stage-error.json")
            if (path / "stage-error.json").exists()
            else "Worker exited; check memory and worker.log"
        )
        raise RuntimeError(f"{name}: {detail}")
    emit(path, name, stage_seconds=time.monotonic() - started)
