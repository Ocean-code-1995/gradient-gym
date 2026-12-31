"""Disposable, networkless Docker interpreter for each MBPP attempt."""

import json
import selectors
import shutil
import subprocess
import uuid
from collections.abc import Iterator
from contextlib import contextmanager

from gradient_gym.config import child_environment

IMAGE = "python:3.11-slim"
# All model code runs inside the container. No mounts or environment forwarding.
WORKER = r"""
import sys,json,io,contextlib
out=sys.stdout
scope={}
for line in sys.stdin:
    buf=io.StringIO()
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            exec(json.loads(line),scope)
        result=[True,buf.getvalue()[:2048],None]
    except BaseException as e:
        kind="syntax" if isinstance(e,SyntaxError) else "assertion" if isinstance(e,AssertionError) else "runtime"
        result=[False,(type(e).__name__+": "+str(e))[:2048],kind]
    print(json.dumps(result),file=out,flush=True)
"""


def image_id() -> str:
    """Require local Docker and a preinstalled image; no implicit pulls."""
    if not shutil.which("docker"):
        raise RuntimeError("Install Docker for isolated evaluation")
    p = subprocess.run(
        ["docker", "image", "inspect", "--format", "{{.Id}}", IMAGE],
        env=child_environment(),
        check=False,
        capture_output=True,
        text=True,
        timeout=15,
    )
    if p.returncode:
        raise RuntimeError(f"Start Docker and run docker pull {IMAGE}")
    return p.stdout.strip()


def ready_image(expected: str | None = None) -> str:
    """Verify the engine, image identity and actual isolated interpreter."""
    try:
        image = image_id()
    except RuntimeError as exc:
        if (
            shutil.which("docker")
            and subprocess.run(
                ["docker", "info", "--format", "{{.ServerVersion}}"],
                check=False,
                env=child_environment(),
                capture_output=True,
                timeout=10,
            ).returncode
        ):
            raise RuntimeError(
                "Start the local Docker engine and recheck scoring."
            ) from exc
        raise
    if expected and expected != image:
        raise RuntimeError("Docker image changed. Restore the original scoring image.")
    try:
        with isolated(image):
            return image
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        raise RuntimeError(
            "Docker sandbox failed. Check local permissions and resources."
        ) from exc


class SandboxMemoryLimit(RuntimeError):
    """Signal a Docker-confirmed memory kill, never an inferred exit code."""


def confirmed_oom(name: str, exit_code: int) -> bool:
    """Check the stopped container before removal; unknown states remain fatal."""
    if exit_code != 137:
        return False
    result = subprocess.run(
        [
            "docker",
            "inspect",
            "--type",
            "container",
            "--format",
            "{{.State.OOMKilled}}",
            name,
        ],
        env=child_environment(),
        capture_output=True,
        timeout=10,
        check=False,
    )
    return result.returncode == 0 and result.stdout.strip() == b"true"


class Session:
    """Exchange bounded messages with one disposable Python interpreter.

    Args:
        proc: Running sandbox process with piped stdin and stdout. The
            isolated context owns shutdown, including on attempt failure.
    """

    def __init__(self, proc: subprocess.Popen[bytes], name: str) -> None:
        self.proc = proc
        self.name = name
        self.last_error: str | None = None

    def execute(self, code: str) -> tuple[bool, str]:
        """Execute code in the current attempt's persistent Python scope.

        Returns:
            Success flag and capped output or exception text.

        Raises:
            TimeoutError: If no complete response arrives within eight seconds.
        """
        import os
        import time

        assert self.proc.stdin and self.proc.stdout
        self.proc.stdin.write(json.dumps(code).encode() + b"\n")
        self.proc.stdin.flush()
        deadline = time.monotonic() + 8
        data = b""
        with selectors.DefaultSelector() as sel:
            sel.register(self.proc.stdout, selectors.EVENT_READ)
            while b"\n" not in data:
                if not sel.select(max(0, deadline - time.monotonic())):
                    raise TimeoutError("Tool timeout")
                block = os.read(self.proc.stdout.fileno(), 16384)
                if not block and confirmed_oom(self.name, self.proc.wait(timeout=5)):
                    raise SandboxMemoryLimit("Docker confirmed memory limit exceeded")
                if not block or len(data) > 32000:
                    raise RuntimeError("Worker stopped or exceeded output limit")
                data += block
        ok, text, error = json.loads(data)
        if (ok and error is not None) or (
            not ok and error not in ("syntax", "runtime", "assertion")
        ):
            raise ValueError("Bad worker response")
        self.last_error = error
        if not isinstance(ok, bool) or not isinstance(text, str):
            raise ValueError("Bad worker response")
        return ok, text


@contextmanager
def isolated(image: str) -> Iterator[Session]:
    """Start a networkless, read-only container for one benchmark attempt.

    Yields:
        A session shared across tool turns and scoring. Closing the context
        ends the process; no Python state is shared with the next attempt.
    """
    name = "gg-" + uuid.uuid4().hex
    args = [
        "docker",
        "run",
        "--pull=never",
        "--name",
        name,
        "-i",
        "--network=none",
        "--read-only",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--user=65534:65534",
        "--memory=256m",
        "--cpus=1",
        "--pids-limit=16",
        image,
        "python",
        "-I",
        "-B",
        "-u",
        "-c",
        WORKER,
    ]
    with subprocess.Popen(
        args, env=child_environment(), stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as proc:
        try:
            s = Session(proc, name)
            if not s.execute("pass")[0]:
                raise RuntimeError("Tool unavailable")
            yield s
        finally:
            try:
                if proc.stdin:
                    proc.stdin.close()
                proc.wait(timeout=1)
            except (BrokenPipeError, subprocess.TimeoutExpired):
                proc.kill()
            finally:
                subprocess.run(
                    ["docker", "rm", "-f", name],
                    env=child_environment(),
                    timeout=10,
                    check=True,
                    capture_output=True,
                )
