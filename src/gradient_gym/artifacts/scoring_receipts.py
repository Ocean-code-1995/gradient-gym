"""Keep short-lived scoring secrets outside portable experiment directories."""

import fcntl
import os
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from .layout import component
from .storage import Row, digest, read, save

TTL = 86400


@contextmanager
def claim(root: Path, key: str, *, blocking: bool = True) -> Iterator[Path]:
    """Serialize publication, retries and removal per generation, including across processes."""
    base = component(root, ".scoring")
    base.mkdir(mode=0o700, exist_ok=True)
    folder = component(base, uuid.UUID(key).hex)
    folder.mkdir(mode=0o700, exist_ok=True)
    for directory in (base, folder):
        if directory.stat().st_mode & 0o077:
            raise ValueError("Scoring directory must be private")
    with component(folder, "lock").open("a") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX | (0 if blocking else fcntl.LOCK_NB))
        expire(folder)
        yield folder


def metadata(folder: Path) -> Row:
    """Read non-secret recovery state under the caller's claim."""
    index = component(folder, "index.json")
    return read(index) if index.exists() else {}


def private_save(folder: Path, name: str, value: Row) -> None:
    """Atomically replace a private document inside an owner-only directory."""
    path = component(folder, name)
    save(path, value)
    path.chmod(0o600)
    with path.open("rb") as stream:
        os.fsync(stream.fileno())
    for parent in (folder, folder.parent, folder.parent.parent):
        fd = os.open(parent, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def remove(folder: Path, reason: str) -> None:
    """Retain the attempt link and a tombstone, never the answers."""
    state = metadata(folder)
    private_save(folder, "index.json", {**state, "removed": reason})
    component(folder, "answers.json").unlink(missing_ok=True)
    component(folder, "progress.json").unlink(missing_ok=True)


def expire(folder: Path) -> None:
    """Delete expired data even if a previous purge was interrupted."""
    state = metadata(folder)
    if state.get("removed") or time.time() >= state.get("expires", 0):
        component(folder, "answers.json").unlink(missing_ok=True)
        component(folder, "progress.json").unlink(missing_ok=True)
        component(folder, "previews.json").unlink(missing_ok=True)
    for tmp in folder.iterdir():
        if len(tmp.suffix) == 33 and not tmp.is_symlink() and tmp.is_file():
            tmp.unlink()


def sweep(root: Path) -> None:
    """Sweep stale caches without disturbing active scorers."""
    base = component(root, ".scoring")
    if base.is_dir():
        for folder in base.iterdir():
            try:
                with claim(root, folder.name, blocking=False):
                    pass
            except (OSError, ValueError):
                continue


def retain(folder: Path, data: Row, expires: float) -> None:
    """Index verified bytes once; retries cannot renew access."""
    state = metadata(folder)
    checksum = digest(data)
    if state.get("removed") or state.get("digest", checksum) != checksum:
        raise ValueError("Discarded or mismatched scoring receipt")
    deadline = min(state.get("expires", expires), expires)
    if deadline <= time.time():
        raise ValueError("Recovery expired")
    private_save(
        folder, "index.json", {**state, "expires": deadline, "digest": checksum}
    )
    private_save(folder, "answers.json", data)


def answers(folder: Path, expected: str) -> Row:
    """Require the exact receipt bound to the original sealed request."""
    state = metadata(folder)
    if state.get("removed") or state.get("expires", 0) <= time.time():
        raise ValueError("No unexpired scoring receipt")
    path = component(folder, "answers.json")
    if path.stat().st_size > 256 * 1024 * 1024 or path.stat().st_mode & 0o077:
        raise ValueError("Invalid scoring cache")
    data = read(path)
    if digest(data) != expected or state.get("digest") != expected:
        raise ValueError("Damaged scoring receipt")
    return data
