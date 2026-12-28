"""Lease independent monitoring to one local process per verified attempt."""

import fcntl
import threading
import time
from pathlib import Path

from gradient_gym.artifacts.layout import component
from gradient_gym.artifacts.manifest import load_manifest
from gradient_gym.artifacts.serialization import read
from gradient_gym.artifacts.telemetry import append_sample
from gradient_gym.execution.providers.contracts import JobRef, ResourceCollector
from gradient_gym.execution.resources import CADENCE


def _active(path: Path, ref: JobRef) -> bool:
    plan = read(component(path, "remote.json"))
    return bool(
        plan["key"] == ref.key
        and plan["job_id"] == ref.job_id
        and plan["account"] == ref.account
        and not plan["released"]
        and plan["state"] == "RUNNING"
        and load_manifest(path).status == "running"
    )


def collect(path: Path, ref: JobRef, collector: ResourceCollector) -> None:
    """Release ownership on exit; never hold the coordinator lock during network I/O."""
    try:
        with component(path, ".live/resources.lock").open("a") as lease:
            fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
            while _active(path, ref):
                started = time.monotonic()
                try:
                    point = collector.sample(ref)
                    if point is None:
                        return
                    with component(path, ".live/monitor.lock").open("a") as lock:
                        fcntl.flock(lock, fcntl.LOCK_EX)
                        if not _active(path, ref):
                            return
                        append_sample(path, point)
                except Exception:
                    # Leave gaps rather than forwarding provider exceptions or stale data.
                    return
                time.sleep(max(0.1, CADENCE - (time.monotonic() - started)))
    except (OSError, ValueError, KeyError):
        return


def monitor(path: Path, ref: JobRef, collector: ResourceCollector | None) -> None:
    """Start optional observation only after job identity has been checked."""
    if collector is not None:
        try:
            threading.Thread(
                target=collect, args=(path, ref, collector), daemon=True
            ).start()
        except RuntimeError:
            return
