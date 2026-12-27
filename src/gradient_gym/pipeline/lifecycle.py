"""Own local locking, request validation and terminal publication."""

import fcntl
from pathlib import Path
from typing import Self

from pydantic import ValidationError, model_validator

from gradient_gym.artifacts.analytics import seal_evaluation
from gradient_gym.artifacts.layout import component, evaluation_dir, identity, locate
from gradient_gym.artifacts.storage import Row, read, save
from gradient_gym.artifacts.writer import ExperimentWriter
from gradient_gym.config.models.recipe import Contract, Profile, Recipe
from gradient_gym.config.profiles import EffectiveProfile
from gradient_gym.execution.cancellation import check_cancel

from .eligibility import Action, validate_shape
from .experiment import run_real
from .smoke import smoke


class LocalRequest(Contract):
    """A persisted launch uses its recorded schedule, never current defaults."""

    profile: Profile
    recipe: Recipe
    effective: EffectiveProfile
    action: Action
    source: str | None

    @model_validator(mode="after")
    def check_request(self) -> Self:
        """Reject inconsistent action, source or profile before acquiring hardware."""
        validate_shape(self.recipe, self.profile, self.action, self.source)
        if self.profile != self.effective.profile:
            raise ValueError("Profile differs from the saved schedule")
        return self


def _run(writer: ExperimentWriter) -> Row:
    path = writer.path
    try:
        job = LocalRequest.model_validate_json(
            component(path, "request.json").read_bytes()
        )
    except ValidationError:
        raise ValueError(
            "Invalid local request; review settings and submit a new run"
        ) from None
    writer.start()
    writer.log_config(job.recipe.model_dump())
    save(path / "config/overrides.json", job.effective.overrides(job.action))
    with (writer.root / ".worker.lock").open("a") as lock:
        if job.profile != "smoke":
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        check_cancel(path)
        result = (
            smoke(path, job.effective)
            if job.profile == "smoke"
            else run_real(path, job.model_dump(), job.recipe, job.effective)
        )
        check_cancel(path)
    if (path / "evaluation.json").exists():
        parent = locate(read(path / "evaluation.json")["run"], writer.root)
        seal_evaluation(parent, evaluation_dir(parent, identity(path)))
    return result


def execute(path: Path) -> None:
    """Finalize one local request, including validation and cancellation failures.

    Real runs compete for a nonblocking lock in the output root. Smoke skips
    the accelerator lock. Seal any child evaluation before marking success.
    A publication failure can leave a run requiring explicit recovery.
    """
    writer = ExperimentWriter.attach(path)
    try:
        result = _run(writer)
    except InterruptedError:
        writer.finish("cancelled")
    except Exception as exc:
        msg = (
            "Local worker busy; retry when idle"
            if isinstance(exc, BlockingIOError)
            else str(exc)
        )
        try:
            writer.finish("failed", error=msg[:900])
        except Exception as failure:
            exc.add_note(f"Finalization failed: {failure}")
        raise
    else:
        writer.finish("succeeded", **result)
