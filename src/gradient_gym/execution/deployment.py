"""Deterministic private deployment. Only Python package files and the lock travel."""

import hashlib
import io
import json
import subprocess
import zipfile
from pathlib import Path
from typing import Any

from huggingface_hub import Volume

from gradient_gym.artifacts.storage import Row

from .providers.huggingface import writer_token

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
    """Use tracked sources, including working edits but never untracked local files."""
    names = subprocess.check_output(
        ["git", "ls-files", "--", "src/gradient_gym/*.py", "uv.lock", "pyproject.toml"],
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


def stage_bundle(api: Any, plan: Row, data: bytes) -> None:
    """Allocate an exclusive private bucket. Never reuse another attempt."""
    bucket = plan["bucket"]
    if hashlib.sha256(data).hexdigest() != plan["sha256"]:
        raise ValueError("Bundle changed")
    api.create_bucket(
        bucket, private=True, exist_ok=False, description=plan["staging_owner"]
    )
    if not api.bucket_info(bucket).private:
        raise ValueError("Bucket is not private")
    api.batch_bucket_files(
        bucket, add=[(data, "input/job.zip"), (b"ready", "output/ready")]
    )


def dispatch(api: Any, plan: Row) -> str:
    """Mount private inputs read-only. Never forward a Jobs token."""
    volumes = [
        Volume(
            type="bucket",
            source=plan["bucket"],
            path=part,
            mount_path="/" + part,
            read_only=part == "input",
        )
        for part in ("input", "output")
    ]
    if plan["stage"] == "evaluation":
        volumes.append(
            Volume(
                type="model",
                source=plan["repo"],
                revision=plan["revision"],
                mount_path="/models/sft",
                read_only=True,
            )
        )
        volumes.append(
            Volume(
                type="model",
                source=plan["recipe"]["model"]["name"],
                revision=plan["recipe"]["model"]["revision"],
                mount_path="/models/base",
                read_only=True,
            )
        )
    return str(
        api.run_job(
            namespace=plan["account"],
            image=IMAGE,
            command=["python", "-c", BOOTSTRAP, plan["sha256"]],
            volumes=volumes,
            flavor=plan["sku"],
            timeout=plan["minutes"] * 60,
            attempts=1,
            labels={"gradient-gym": plan["key"]},
            secrets={"GG_UPLOAD": writer_token()}
            if plan["stage"] == "training"
            else None,
        ).id
    )
