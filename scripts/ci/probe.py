"""Check a wheel-style core install and an extracted worker with locked dependencies."""

import argparse
import os
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CHECK = Path(__file__).with_name("verify_imports.py")


def probe(version: str) -> None:
    """Use disposable environments; never sync the developer's virtualenv."""
    with tempfile.TemporaryDirectory(prefix="gradient gym ") as tmp:
        base = Path(tmp)
        worker = base / "worker"
        worker.mkdir()
        env = {**os.environ, "HF_HUB_OFFLINE": "1", "PYTHONNOUSERSITE": "1"}
        for name in (
            "PYTHONPATH",
            "PYTHONHOME",
            "VIRTUAL_ENV",
            "UV_PROJECT_ENVIRONMENT",
            "UV_PYTHON",
        ):
            env.pop(name, None)

        def run(args: list[str], cwd: Path, **extra: str) -> None:
            subprocess.run(args, cwd=cwd, env={**env, **extra}, check=True, timeout=600)

        sync = ["uv", "sync", "--locked", "--python", version, "--no-dev"]
        core = base / "core"
        run([*sync, "--no-editable"], ROOT, UV_PROJECT_ENVIRONMENT=str(core))
        python = str(core / "bin/python")
        run([python, "-I", str(CHECK), "core", version], base)
        run([str(core / "bin/gradient-gym"), "--help"], base)
        # Only archive creation uses checkout code. The probe below cannot see it.
        run(
            [
                python,
                "-c",
                "import io,zipfile; from gradient_gym.execution.deployment import bundle; "
                "archive,_=bundle(dict(stage='probe')); "
                "zipfile.ZipFile(io.BytesIO(archive)).extractall()",
            ],
            worker,
            PYTHONPATH=str(ROOT / "src"),
        )
        run([*sync, "--extra", "training", "--no-install-project"], worker)
        run(
            [str(worker / ".venv/bin/python"), "-P", str(CHECK), "worker", version],
            worker,
            PYTHONPATH="src",
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", choices=["3.11", "3.12", "3.13"])
    probe(parser.parse_args().version)
