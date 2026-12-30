"""Exercise the packaged launcher without installing GPU dependencies."""

import io
import os
import subprocess
import sys
import venv
import zipfile
from pathlib import Path

import pytest

from gradient_gym.execution.deployment import bundle


@pytest.mark.parametrize("stage", ["probe", "training"])
def test_packaged_worker_uses_synced_environment(tmp_path: Path, stage: str) -> None:
    """A base Python on PATH must not override the worker virtual environment."""
    root = tmp_path / "worker archive"
    archive, _ = bundle({"stage": stage})
    with zipfile.ZipFile(io.BytesIO(archive)) as package:
        package.extractall(root)

    # Stand in for uv sync with a real, isolated venv and one venv-only import.
    env_dir = root / ".venv"
    venv.create(env_dir, with_pip=False, symlinks=True)
    site = next((env_dir / "lib").glob("python*/site-packages"))
    (site / "worker_dependency.py").write_text("installed = True\n", encoding="utf-8")
    worker = root / "src/gradient_gym/execution/worker.py"
    worker.write_text(
        """
import os
import sys
from pathlib import Path

import worker_dependency

assert worker_dependency.installed
assert Path(sys.prefix) == Path.cwd() / ".venv"
assert os.environ.get("GG_UPLOAD") == os.environ.get("EXPECTED_UPLOAD")
print("worker ready")
""",
        encoding="utf-8",
    )
    # The image has a system Python on PATH, not an activated project venv.
    base = Path(sys.executable).resolve()
    env = {"PATH": str(base.parent) + os.pathsep + os.defpath}
    if stage == "training":
        env.update(GG_UPLOAD="synthetic", EXPECTED_UPLOAD="synthetic")
    result = subprocess.run(
        [
            str(base),
            "-I",
            "-c",
            """
import os
import runpy
from unittest.mock import patch

def sync(command, *, check):
    assert command[:2] == ["uv", "sync"] and check
    assert "GG_UPLOAD" not in os.environ

# macOS can find the venv even with a bare argv[0]; Linux uses PATH.
execv = os.execv
def launch(executable, args):
    assert args[0] == os.fspath(executable), "argv[0] must identify the venv Python"
    execv(executable, args)

with patch("subprocess.run", sync), patch("os.execv", launch):
    runpy.run_path("launch.py", run_name="__main__")
""",
        ],
        cwd=root,
        env=env,
        text=True,
        stdout=subprocess.PIPE,
        check=True,
        timeout=30,
    )
    assert result.stdout.splitlines() == [
        "GG_SETUP started",
        "GG_SETUP ready",
        "worker ready",
    ]
