"""Deterministic private deployment. Only Python package files and the lock travel."""

import io
import json
import subprocess
import zipfile
from pathlib import Path

from gradient_gym.artifacts.storage import Row
from gradient_gym.config import child_environment

IMAGE = "ghcr.io/astral-sh/uv@sha256:85d4cb1afa769a7338e095b927bee941cf5ec92266c7424b3f6c0f2748567248"
COURSE_REV = "65b2aa74e5b3e6bb1abaea2228ee7cdb3220a4c1"
COURSE_SHA = "f252460c40be0232f70cbb84737aa8d7066d2ccc63fbae640cf001beab63d403"
ROOT = Path(__file__).resolve().parents[3]
BOOTSTRAP = """import hashlib,os,sys,zipfile
from pathlib import Path
archive=Path('/input/job.zip')
if hashlib.sha256(archive.read_bytes()).hexdigest()!=sys.argv[1]:raise ValueError('Bundle mismatch')
os.chdir('/tmp')
with zipfile.ZipFile(archive) as z:z.extractall('gym')
os.chdir('gym')
os.execvp('python',['python','launch.py'])
"""


def bundle(payload: Row) -> tuple[bytes, list[str]]:
    """Package the reviewed worker from tracked paths and current file contents.

    Include Python sources, project metadata, the lock, job payload and launcher.
    Uncommitted edits to tracked files change the archive digest, even when
    only documentation changed. Never include the local run directory.

    Returns:
        Reproducible ZIP bytes for staging and the list of archive entries.
    """
    names = subprocess.check_output(
        ["git", "ls-files", "--", "src/gradient_gym/*.py", "uv.lock", "pyproject.toml"],
        env=child_environment(),
        cwd=ROOT,
        text=True,
    ).splitlines()
    if "uv.lock" not in names or "src/gradient_gym/execution/worker.py" not in names:
        raise ValueError("Run from a complete Gradient Gym checkout")
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        for name in sorted(names):
            path = ROOT / name
            if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
                raise ValueError("Unsafe package file")
            archive.writestr(zipfile.ZipInfo(name), path.read_bytes())
        archive.writestr(
            zipfile.ZipInfo("job.json"), json.dumps(payload, sort_keys=True)
        )
        archive.writestr(
            zipfile.ZipInfo("launch.py"),
            (ROOT / "src/gradient_gym/execution/launch.py").read_bytes(),
        )
    return stream.getvalue(), names + ["job.json", "launch.py"]
