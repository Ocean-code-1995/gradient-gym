"""Recover optional live module frames independently of core job events."""

from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from gradient_gym.artifacts import ExperimentWriter
from gradient_gym.artifacts.optimization import LIMIT, Frame
from gradient_gym.artifacts.storage import Row
from gradient_gym.config.models.diagnostics import OPTIONS, SCALARS, DiagnosticsConfig


def recover(writer: ExperimentWriter, plan: Row, transfers: Any) -> None:
    """Allow only observations authorized by the submitted recipe."""
    if plan.get("stage") != "training":
        return
    policy = DiagnosticsConfig.model_validate(
        plan["recipe"]["training"].get("diagnostics", {})
    )
    if not policy.modules:
        return
    seen = {f.name for f in (writer.path / ".live").glob("gradient-*.json")}
    forbidden = set(OPTIONS) - set(SCALARS) - set(policy.enabled)
    with TemporaryDirectory() as tmp:
        for file in transfers.gradients(plan["bucket"], seen, Path(tmp)):
            if file.stat().st_size > LIMIT:
                continue
            frame = Frame.model_validate_json(file.read_bytes())
            if frame.interval != policy.interval or (
                frame.step and not policy.scheduled(frame.step, frame.total)
            ):
                continue
            if any(t.model_fields_set & forbidden for t in frame.rows):
                continue
            writer.log_optimization(frame.model_dump(exclude_none=True))
