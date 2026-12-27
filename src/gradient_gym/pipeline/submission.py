"""Register idempotent local requests and launch their coordinator."""

import sys
from pathlib import Path

from gradient_gym.artifacts.layout import ROOT, check_destination, file, locate
from gradient_gym.artifacts.storage import emit, read, save
from gradient_gym.artifacts.writer import ExperimentWriter
from gradient_gym.config.models.recipe import Profile, Recipe

from .eligibility import validate_operation
from .processes import launch


def submit(
    recipe: Recipe,
    profile: Profile,
    action: str,
    key: str,
    source: str | None = None,
    root_override: Path | None = None,
) -> Path:
    """Validate and reserve a local request before launching a detached worker.

    Args:
        recipe: Experiment settings copied before recording the request.
        profile: Schedule to resolve and persist for the worker.
        action: Operation accepted by local eligibility checks.
        key: UUID for retries of this exact request within the selected root.
        source: Parent run ID for resume or saved evaluation.
        root_override: Configured root taking precedence over the recipe.

    Returns:
        New or previously reserved run directory, not a completion signal.

    Raises:
        ValueError: If the operation is ineligible or the key has different inputs.
    """
    root = (
        root_override
        or Path(recipe.artifacts.output_dir or ROOT).expanduser().resolve()
    )
    _, warning = check_destination(root)
    if warning:
        print(warning, file=sys.stderr)
    recipe = recipe.model_copy(deep=True)
    recipe.artifacts.output_dir = None
    args = {
        "recipe": recipe.model_dump(),
        "profile": profile,
        "effective": validate_operation(
            root, recipe, profile, action, source
        ).model_dump(),
        "action": action,
        "source": source,
    }

    exp = recipe.experiment
    try:
        writer = ExperimentWriter(
            exp.name,
            exp.run_name or action,
            root_dir=root,
            seed=exp.seed,
            tags=exp.tags,
            key=key,
            parent_run=source,
        )
        path = writer.path
    except FileExistsError:
        path = locate(key, root)
        if read(path / "request.json") != args:
            raise ValueError("Request ID reused for a different operation") from None
        return path
    save(path / "request.json", args)
    emit(path, "queue", status="queued", profile=profile)
    try:
        pid = launch(path, root, key)
    except OSError as exc:
        writer.finish("failed", error=str(exc))
        raise
    save(file(path, "pid.json"), pid)
    return path
