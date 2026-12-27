"""Read and verify the prepared dataset shared by training and evaluation."""

from pathlib import Path

from gradient_gym.artifacts.layout import file
from gradient_gym.artifacts.storage import Row, digest, read


def verified(path: Path) -> Row:
    """Reject stale or modified prepared inputs."""
    payload = read(file(path, "prepared.json"))
    if digest(payload) != read(file(path, "dataset-report.json"))["prepared_hash"]:
        raise ValueError("Prepared data changed; prepare again")
    return payload
