"""Read and verify the prepared dataset shared by training and evaluation."""

from pathlib import Path

from gradient_gym.artifacts.layout import file
from gradient_gym.artifacts.storage import Row, digest, read


def verified(path: Path) -> Row:
    """Verify the saved payload against its quality report before use.

    Training consumes conversations and labels; evaluation consumes tasks
    and tools. A matching digest checks content, not model eligibility.

    Raises:
        ValueError: If the payload digest changed since preparation.
    """
    payload = read(file(path, "prepared.json"))
    if digest(payload) != read(file(path, "dataset-report.json"))["prepared_hash"]:
        raise ValueError("Prepared data changed; prepare again")
    return payload
