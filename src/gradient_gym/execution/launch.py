"""Isolate course dependencies from the locked SFT environment."""

import hashlib
import json
import os
import subprocess
import urllib.request
from pathlib import Path

COURSE_COMMAND_V1 = [
    "uv",
    "run",
    "--no-project",
    "evaluate.py",
    "--models",
    "/models/base",
    "/models/sft",
    "--tokenizer",
    "/models/base",
    "--num-problems",
    "257",
    "--num-samples",
    "3",
]


def publish(result: dict[str, object]) -> None:
    """Publish an immutable receipt before its completion digest."""
    data = json.dumps(result, allow_nan=False).encode()
    Path("/output/result.json").write_bytes(data)
    Path("/output/result.sha256").write_text(hashlib.sha256(data).hexdigest())


def main() -> None:
    """Start the approved stage from the extracted worker archive.

    Course evaluation checks candidate files and the pinned evaluator before
    publishing aggregate logs. Probe and training instead install the locked
    training environment and replace this process with the CUDA worker.
    """
    job = json.loads(Path("job.json").read_text())
    secret = os.environ.pop("GG_UPLOAD", None)
    if job["stage"] == "evaluation" and not job.get("design"):
        for name, expected in job["files"].items():
            if Path(name).name != name:
                raise ValueError("Invalid model filename")
            with (Path("/models/sft") / name).open("rb") as src:
                if hashlib.file_digest(src, "sha256").hexdigest() != expected:
                    raise ValueError("Candidate checksum mismatch")
        url = (
            "https://raw.githubusercontent.com/huggingface/training-agents-course/"
            + job["course_revision"]
            + "/scripts/unit1/evaluate.py"
        )
        with urllib.request.urlopen(url, timeout=45) as response:
            code = response.read()
        if hashlib.sha256(code).hexdigest() != job["course_sha"]:
            raise ValueError("Evaluator checksum mismatch")
        Path("evaluate.py").write_bytes(code)
        command = COURSE_COMMAND_V1
        logs = []
        with subprocess.Popen(command, stdout=subprocess.PIPE, text=True) as proc:
            assert proc.stdout
            for line in proc.stdout:
                if line.startswith(("[eval]", "[compare]")):
                    print(line, flush=True)
                    logs.append(line.rstrip())
            if proc.wait():
                raise RuntimeError("Course evaluator failed")
        publish(
            {
                "version": job["receipt_version"],
                "stage": "evaluation",
                "key": job["key"],
                "command": command,
                "logs": logs,
                "events": [],
            }
        )
    else:
        print("GG_SETUP started", flush=True)
        subprocess.run(
            [
                "uv",
                "sync",
                "--frozen",
                "--no-dev",
                "--extra",
                "training",
                "--no-install-project",
            ],
            check=True,
        )
        print("GG_SETUP ready", flush=True)
        if secret:
            os.environ["GG_UPLOAD"] = secret
        os.environ["PYTHONPATH"] = "src"
        # CPython on Linux uses argv[0] to locate pyvenv.cfg. A bare "python"
        # can select the system installation on PATH instead of the synced venv.
        python = ".venv/bin/python"
        os.execv(
            python,
            [
                python,
                "-m",
                "gradient_gym.execution.benchmark"
                if job.get("design")
                else "gradient_gym.execution.worker",
            ],
        )


if __name__ == "__main__":
    main()
