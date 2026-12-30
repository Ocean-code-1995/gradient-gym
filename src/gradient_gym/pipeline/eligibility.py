"""Local action eligibility shared by previews, submission and worker reads."""

from pathlib import Path
from typing import Literal, get_args

from gradient_gym.artifacts.layout import component, file, locate
from gradient_gym.artifacts.manifest import Manifest, fingerprint, load_manifest
from gradient_gym.artifacts.storage import Row, candidate_digest, digest, read, redact
from gradient_gym.config.models.recipe import Profile, Recipe
from gradient_gym.config.profiles import EffectiveProfile, resolve_profile
from gradient_gym.execution.contracts import Performance

Action = Literal[
    "run", "prepare", "validate", "baseline", "resume", "evaluate", "fresh"
]
SAVED_ACTIONS = ("resume", "evaluate", "fresh")
PREPARED_FILES = (
    "resolved.json",
    "dataset-report.json",
    "prepared.json",
    "split-manifest.json",
)


def _sealed_json(path: Path, target: Path, manifest: Manifest) -> Row:
    """Check only the dependency being consumed, not unrelated archived outputs."""
    name = target.relative_to(path).as_posix()
    expected = next((item for item in manifest.artifacts if item.path == name), None)
    if not expected or not target.is_file() or fingerprint(target) != expected.sha256:
        raise ValueError(f"Missing, unsealed or changed {name}; choose another run")
    value = read(target)
    if not isinstance(value, dict):
        raise ValueError(f"Invalid {name}; choose another run")
    return value


def _prepared(
    path: Path,
    manifest: Manifest,
    recipe: Recipe,
    profile: Profile,
    effective: EffectiveProfile,
) -> bool:
    if manifest.status != "succeeded" or not manifest.completed_at:
        raise ValueError("Choose a successful sealed run")
    if (path / "remote.json").exists() or recipe.execution.provider != "local":
        raise ValueError("Use Jobs for remote checkpoints")
    prior = _sealed_json(path, component(path, "request.json"), manifest)
    if prior.get("profile") == "smoke" or prior.get("action") not in (
        "prepare",
        "baseline",
        "run",
        "resume",
    ):
        raise ValueError("Choose a real prepare, baseline, run or resume source")
    if (
        prior.get("profile") != profile
        or prior.get("effective") != effective.model_dump()
        or Recipe.model_validate(prior["recipe"]) != recipe
    ):
        raise ValueError(
            "Saved recipe or effective profile differs; review the original settings"
        )
    resolved, report, data, split = [
        _sealed_json(path, file(path, name), manifest) for name in PREPARED_FILES
    ]
    pinned = recipe.model_copy(deep=True)
    actual = Recipe.model_validate(resolved)
    pinned.model.revision = actual.model.revision
    pinned.data.revision = actual.data.revision
    pinned.data.benchmark_revision = actual.data.benchmark_revision
    if pinned != actual:
        raise ValueError("Resolved settings do not match the saved recipe")
    if report.get("prepared_hash") != digest(data) or report.get(
        "assignments"
    ) != split.get("assignments"):
        raise ValueError("Prepared data changed; prepare again")
    if not data.get("partitions", {}).get("train") or not data.get("raw", {}).get(
        "train"
    ):
        raise ValueError("Missing prepared training examples; prepare again")
    if not isinstance(data.get("tasks"), list):
        raise ValueError("Invalid prepared tasks; prepare again")
    if bool(data["tasks"]) != bool(recipe.data.split.validation) or sorted(
        task["task_id"] for task in data["tasks"]
    ) != sorted(split["assignments"]["validation"]):
        raise ValueError("Prepared tasks differ from the validation split")
    return bool(data["tasks"])


def _candidate(path: Path, manifest: Manifest, tasks: bool) -> None:
    if not tasks:
        raise ValueError("Saved evaluation needs validation tasks")
    if manifest.metadata.get("action") not in ("run", "resume"):
        raise ValueError("Train from prepared data before evaluating")
    checkpoint = _sealed_json(
        path, component(path, "checkpoints/manifest.json"), manifest
    )
    if checkpoint.get("retained") is not True:
        raise ValueError(
            "No retained checkpoint; train with checkpoint retention enabled"
        )
    perf = Performance.model_validate(
        _sealed_json(path, file(path, "training.json"), manifest)
    )
    if not perf.weight_update or not perf.candidate_digest:
        raise ValueError("Missing a verified weight update")
    folder = file(path, "candidate")
    sealed = {
        entry.path.removeprefix("checkpoints/final/"): entry.sha256
        for entry in manifest.artifacts
        if entry.path.startswith("checkpoints/final/")
    }
    if (
        not folder.is_dir()
        or checkpoint.get("digest") != perf.candidate_digest
        or digest(sealed) != perf.candidate_digest
        or candidate_digest(folder) != perf.candidate_digest
    ):
        raise ValueError("Missing or changed candidate; choose another checkpoint")


def saved_actions(
    path: Path,
    recipe: Recipe,
    profile: Profile,
    effective: EffectiveProfile,
    *,
    resume_only: bool = False,
) -> dict[str, str | None]:
    """Return denial reasons keyed by action, using None for an allowed action.

    Resume needs compatible prepared inputs. Evaluation also needs tasks and
    an intact candidate. A missing checkpoint need not prevent resume.
    """
    reasons: dict[str, str | None] = {}
    try:
        manifest = load_manifest(path)
        tasks = _prepared(path, manifest, recipe, profile, effective)
        reasons["resume"] = None
        if not resume_only:
            _candidate(path, manifest, tasks)
            reasons.update(evaluate=None, fresh=None)
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as exc:
        reason = (
            str(exc)
            if type(exc) is ValueError
            else "Invalid saved metadata; verify the source run"
        )
        for action in SAVED_ACTIONS:
            reasons.setdefault(action, reason)
    return reasons


def available_actions(path: Path, request: Row) -> dict[str, str | None]:
    """Describe local actions without requiring a model runtime."""
    try:
        recipe = Recipe.model_validate(request["recipe"])
        profile = request["profile"]
        effective = resolve_profile(recipe, profile)
    except (KeyError, ValueError):
        return dict.fromkeys(SAVED_ACTIONS, "Invalid saved settings")
    return saved_actions(path, recipe, profile, effective)


def require_source(
    root: Path,
    source: str,
    action: str,
    recipe: Recipe,
    profile: Profile,
    effective: EffectiveProfile,
) -> Path:
    """Recheck the sealed source before use; a successful preview is not a lease."""
    path = locate(source, root)
    reason = saved_actions(
        path, recipe, profile, effective, resume_only=action == "resume"
    )[action]
    if reason:
        raise ValueError(reason)
    return path


def validate_shape(
    recipe: Recipe, profile: Profile, action: str, source: str | None
) -> None:
    """Check invariant local action rules at submission and worker startup."""
    if (
        source == ""
        or action not in get_args(Action)
        or (action in SAVED_ACTIONS) != (bool(source))
    ):
        raise ValueError("Only resume, evaluate and fresh require a saved source")
    if recipe.execution.provider != "local":
        raise ValueError("Use gradient-gym jobs review before remote execution")
    if profile == "smoke" and action != "run":
        raise ValueError("Synthetic replay supports run only")
    if action == "baseline" and not recipe.data.split.validation:
        raise ValueError("Baseline needs a validation split")
    if redact(recipe.model_dump()) != recipe.model_dump():
        raise ValueError("Remove credentials from experiment metadata")


def validate_operation(
    root: Path, recipe: Recipe, profile: Profile, action: str, source: str | None
) -> EffectiveProfile:
    """Reject invalid local requests before creating a record or starting a worker."""
    if recipe.training.selection.strategy == "lora" and action in ("run", "resume"):
        from importlib.util import find_spec

        from .lora_preview import require_review

        if profile == "smoke" or not find_spec("peft"):
            raise ValueError(
                "Choose Quick or Development with the PEFT training extra installed"
            )
        require_review(root, recipe)
    validate_shape(recipe, profile, action, source)
    effective = resolve_profile(recipe, profile)
    if source is not None:
        require_source(root, source, action, recipe, profile, effective)
    return effective
