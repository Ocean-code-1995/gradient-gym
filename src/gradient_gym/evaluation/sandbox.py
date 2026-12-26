"""Disposable, networkless Docker interpreter for each MBPP attempt."""

import json
import selectors
import shutil
import subprocess
import uuid
from collections.abc import Iterator
from contextlib import contextmanager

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
        result=[True,buf.getvalue()[:2048]]
    except BaseException as e:
        result=[False,(type(e).__name__+": "+str(e))[:2048]]
    print(json.dumps(result),file=out,flush=True)
"""


def image_id() -> str:
    """Require local Docker and a preinstalled image; no implicit pulls."""
    if not shutil.which("docker"):
        raise RuntimeError("Install Docker for isolated evaluation")
    p = subprocess.run(
        ["docker", "image", "inspect", "--format", "{{.Id}}", IMAGE],
        check=False,
        capture_output=True,
        text=True,
        timeout=15,
    )
    if p.returncode:
        raise RuntimeError(f"Start Docker and run docker pull {IMAGE}")
    return p.stdout.strip()


class Session:
    """Bounded JSON line exchange with a single disposable interpreter."""

    def __init__(self, proc: subprocess.Popen[bytes]):
        self.proc = proc

    def execute(self, code: str) -> tuple[bool, str]:
        """Return status and capped output. Timeouts terminate the attempt."""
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
                if not block or len(data) > 32000:
                    raise RuntimeError("Worker stopped or exceeded output limit")
                data += block
        ok, text = json.loads(data)
        if not isinstance(ok, bool) or not isinstance(text, str):
            raise ValueError("Bad worker response")
        return ok, text


@contextmanager
def isolated(image: str) -> Iterator[Session]:
    """No credentials, host files, network, capabilities or writable root."""
    name = "gg-" + uuid.uuid4().hex
    args = [
        "docker",
        "run",
        "--rm",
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
    with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        try:
            s = Session(proc)
            if not s.execute("pass")[0]:
                raise RuntimeError("Tool unavailable")
            yield s
        finally:
            if proc.stdin:
                proc.stdin.close()
            try:
                proc.wait(timeout=1)
            except subprocess.TimeoutExpired:
                subprocess.run(
                    ["docker", "rm", "-f", name],
                    timeout=10,
                    check=False,
                    capture_output=True,
                )
                proc.kill()
