"""Check whether a sealed evaluation can supply compatible baseline scores."""

from pathlib import Path

from gradient_gym.artifacts.layout import evaluation_dir, identity
from gradient_gym.artifacts.manifest import load_manifest
from gradient_gym.artifacts.reader import verify
from gradient_gym.artifacts.storage import Row, digest, read

from .seeds import attempt_seed


def valid_baseline(rows: list[Row], info: Row) -> bool:
    """Verify a complete, one-to-one join before reusing baseline scores."""
    expected = {(task, i) for task in info["ids"] for i in range(info["attempts"])}
    fingerprint = digest(info)
    if len(rows) != len(expected):
        return False
    for row in rows:
        task, i = row["task_id"], row["attempt"]
        if (
            (task, i) not in expected
            or row["role"] != "base"
            or row["protocol"] != fingerprint
        ):
            return False
        if row["seed"] != attempt_seed(info["seed"], task, i):
            return False
        if (
            row["total"] <= 0
            or not 0 <= row["passed"] <= row["total"]
            or row["score"] != row["passed"] / row["total"]
        ):
            return False
        expected.remove((task, i))
    return not expected


def reusable_baseline(previous: Path, info: Row) -> list[Row] | None:
    """Find sealed baseline scores compatible with the current protocol.

    Returns:
        Complete base attempts, or None when there is no cached baseline
        or the protocol changed. The coordinator then runs fresh inference.

    Raises:
        ValueError: If matching records fail integrity or completeness checks.
            Request a fresh evaluation rather than trusting partial scores.
    """
    if not (previous / "evaluation.json").exists():
        return None
    original = evaluation_dir(previous, identity(previous))
    if (
        not (original / "base.json").exists()
        or read(original / "protocol.json") != info
    ):
        return None
    record = load_manifest(original)
    if (
        record.status != "succeeded"
        or record.run_id != identity(previous)
        or record.evaluation_id != identity(previous)
        or not {"base.json", "protocol.json"}
        <= {item.path for item in record.artifacts}
        or verify(original)
    ):
        raise ValueError("Unverified baseline; use fresh evaluation")
    rows = read(original / "base.json")
    if not valid_baseline(rows, info):
        raise ValueError("Incomplete baseline")
    return rows
