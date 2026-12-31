"""Checkpoint non-executable scoring results inside a claimed receipt directory."""

from pathlib import Path

from .layout import component
from .scoring_receipts import private_save
from .storage import Row, digest, read


def checkpoint(
    folder: Path, binding: str, results: list[Row], failure: Row | None = None
) -> None:
    """Replace one coherent prefix; never persist program text or exception details."""
    payload = {"binding": binding, "results": results, "failure": failure}
    private_save(
        folder, "progress.json", {"payload": payload, "checksum": digest(payload)}
    )


def restore(folder: Path, binding: str) -> Row:
    """Require matching receipt, scoring design and checksum to resume a prefix."""
    file = component(folder, "progress.json")
    if not file.exists():
        return {"results": [], "failure": None}
    item = read(file)
    payload: Row = item["payload"]
    if payload["binding"] != binding or digest(payload) != item["checksum"]:
        raise ValueError("Scoring progress changed; cannot resume")
    return payload
