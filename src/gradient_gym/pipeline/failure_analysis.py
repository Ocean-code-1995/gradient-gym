"""Join sealed Standard outcomes to canonical attempts and gate private inspection."""

from pathlib import Path
from typing import Literal, get_args

from gradient_gym.artifacts import previews
from gradient_gym.artifacts.layout import component, identity
from gradient_gym.artifacts.manifest import load_manifest
from gradient_gym.artifacts.storage import Row, digest, read, save
from gradient_gym.evaluation.diagnostics import Outcome, Phase

from .evidence import verified_source
from .observations import observations

Action = Literal["summary", "reveal", "delete"]


def publish(
    path: Path, folder: Path, design: Row, rows: list[Row], answers: list[str]
) -> None:
    """Seal generated roles only; reused answers are never copied."""
    evidence = {
        "version": 1,
        "evaluation": identity(path),
        "protocol": digest(design["protocol"]),
        "rows": rows,
    }
    save(folder / "diagnostics.json", evidence)
    if design.get("previews") is True:
        previews.keep(path, digest(evidence), answers)


def breakdown(
    path: Path,
    action: Action = "summary",
    index: int = -1,
    *,
    include_preview_state: bool = True,
) -> Row:
    """Require sealed evidence and exact one-to-one alignment before disclosure."""
    folder, protocol, course = verified_source(path)
    inventory = {a.path for a in load_manifest(folder).artifacts}
    if course or "diagnostics.json" not in inventory:
        if action != "summary":
            raise ValueError("No answer previews")
        return {"available": False}
    if "models.json" not in inventory:
        raise ValueError("Missing evaluation design")
    design = read(component(folder, "models.json"))
    evidence = read(component(folder, "diagnostics.json"))
    if (
        evidence["version"] != 1
        or evidence["evaluation"] != identity(path)
        or evidence["protocol"] != digest(protocol)
        or design["protocol"] != protocol
    ):
        raise ValueError("Wrong diagnostics")
    expected = {
        (r["role"], r["task_id"], r["attempt"]): r
        for r in observations(path)
        if not design["reuse"] or r["role"] == "sft"
    }
    rows = []
    for i, item in enumerate(evidence["rows"]):
        ref = expected.pop((item["role"], item["task_id"], item["attempt"]), None)
        if (
            not ref
            or any(item[k] != v for k, v in ref.items() if k != "score")
            or item["outcome"] not in get_args(Outcome)
            or item["phase"] not in get_args(Phase)
            or (item["passed"] == item["total"]) != (item["outcome"] == "passed")
            or (item["phase"] == "complete") != (item["outcome"] == "passed")
        ):
            raise ValueError("Invalid attempt diagnostics")
        rows.append(
            {**ref, "index": i, "phase": item["phase"], "outcome": item["outcome"]}
        )
    if expected:
        raise ValueError("Missing attempt diagnostics")
    private = design.get("previews") is True
    if action == "reveal" and not (private and 0 <= index < len(rows)):
        raise ValueError("Preview not authorized")
    state = (
        previews.access(path, digest(evidence), action, index)
        if private and include_preview_state
        else {}
    )
    if action == "reveal":
        return state
    return {"available": True, "retained": private, "rows": rows, **state}
