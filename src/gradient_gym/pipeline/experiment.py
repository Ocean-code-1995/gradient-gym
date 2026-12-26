"""Shared, durable experiment runner for CLI and local HTTP adapters."""

import fcntl
import os
import platform
import subprocess
import sys
import time
from importlib.metadata import version
from pathlib import Path

from gradient_gym.artifacts.layout import (
    check_destination,
    evaluation_dir,
    file,
    identity,
    locate,
)
from gradient_gym.artifacts.storage import (
    ROOT,
    Row,
    candidate_digest,
    digest,
    emit,
    read,
    run_path,
    save,
)
from gradient_gym.config.models.recipe import Profile, Recipe
from gradient_gym.evaluation.comparison.paired import persist
from gradient_gym.pipeline.control import check_cancel
from gradient_gym.pipeline.preparation import prepare, verified


def submit(
    recipe: Recipe,
    profile: Profile,
    action: str,
    key: str,
    source: str | None = None,
    root_override: Path | None = None,
) -> Path:
    """Create a job once per key. The worker survives browser closure."""
    if source and profile == "smoke":
        raise ValueError("Synthetic replays have no trained candidate to evaluate")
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
        "action": action,
        "source": source,
    }
    from gradient_gym.artifacts.storage import redact
    from gradient_gym.artifacts.writer import ExperimentWriter

    if redact(args) != args:
        raise ValueError("Remove credentials from experiment metadata")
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
        with file(path, "worker.log").open("w") as log:
            proc = subprocess.Popen(
                [sys.executable, "-m", "gradient_gym.pipeline.worker", key],
                start_new_session=True,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=log,
                env={
                    **os.environ,
                    "GG_HOME": str(root),
                    "HF_HUB_DISABLE_IMPLICIT_TOKEN": "1",
                    "TOKENIZERS_PARALLELISM": "false",
                },
            )
    except OSError as exc:
        writer.finish("failed", error=str(exc))
        raise
    save(file(path, "pid.json"), proc.pid)
    return path


def stage(path: Path, source: Path, folder: Path, name: str) -> None:
    """Use a fresh process per stage to release accelerator allocations."""
    check_cancel(path)
    emit(path, name, status="running")
    started = time.monotonic()
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "gradient_gym.pipeline.worker",
            identity(path),
            identity(source),
            identity(source if (source / "manifest.json").exists() else path),
            name,
        ],
        check=False,
    )
    if result.returncode:
        check_cancel(path)
        detail = (
            read(path / "stage-error.json")
            if (path / "stage-error.json").exists()
            else "Worker exited; check memory and worker.log"
        )
        raise RuntimeError(f"{name}: {detail}")
    emit(path, name, stage_seconds=time.monotonic() - started)


def protocol(source: Path, profile: str) -> Row:
    """Fingerprint all shared comparison inputs, including tool runtime."""
    import torch

    from gradient_gym.evaluation.harness import GENERATION, PROMPT_V1, TURNS
    from gradient_gym.evaluation.sandbox import image_id
    from gradient_gym.execution.hardware import describe, select_device

    config = Recipe.model_validate(read(file(source, "resolved.json")))
    device = select_device(config.execution, torch)
    data = verified(source)
    return {
        "profile": profile,
        "model": config.model.model_dump(),
        "ids": [p["task_id"] for p in data["tasks"]],
        "tasks": digest(data["tasks"]),
        "tools": digest(data["tools"]),
        "seed": config.experiment.seed,
        "image": image_id(),
        "tokenizer": config.model.revision,
        "device": str(device),
        "hardware": describe(device, torch),
        "platform": platform.platform(),
        "attempts": 1 if profile == "quick" else 3,
        "prompt": digest(PROMPT_V1),
        "generation": GENERATION,
        "turns": TURNS,
        "versions": {
            p: version(p) for p in ("transformers", "torch", "trl", "datasets")
        },
        "harness": digest(
            [
                p.read_text()
                for p in sorted((Path(__file__).parents[1] / "evaluation").glob("*.py"))
            ]
        ),
    }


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
        if row["seed"] != (info["seed"] + task * 101 + i) % 2**32:
            return False
        if (
            row["total"] <= 0
            or not 0 <= row["passed"] <= row["total"]
            or row["score"] != row["passed"] / row["total"]
        ):
            return False
        expected.remove((task, i))
    return not expected


def run_real(path: Path, request: Row, recipe: Recipe) -> Row:
    """Run a paired experiment or evaluate a previously saved candidate."""
    import shutil

    profile = request["profile"]
    if request["action"] in ("run", "resume"):
        from gradient_gym.models.loading import preflight

        preflight(recipe, path)
    source = run_path(request["source"]) if request["source"] else path
    previous = source
    if source != path:
        if request["action"] != "resume" and not (file(source, "candidate")).is_dir():
            raise ValueError("No completed candidate")
        for f in (
            "resolved.json",
            "dataset-report.json",
            "prepared.json",
            "split-manifest.json",
        ):
            file(path, f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(file(source, f), file(path, f))
        if request["action"] == "resume":
            source = path
    else:
        emit(path, "prepare", status="running")
        report = prepare(path, recipe, profile, request["action"] == "validate")
        if request["action"] in ("validate", "prepare"):
            return {"rows": report["rows"]}
    if (
        not verified(source)["tasks"]
        and source == path
        and profile == "development"
        and request["action"] != "baseline"
    ):
        emit(
            path, "training", detail="No validation tasks; training only, no comparison"
        )
        stage(path, source, path, "training")
        return {"training_only": True}
    if not verified(source)["tasks"]:
        raise ValueError(
            "Development evaluation needs validation IDs; use a grouped split"
        )
    owner = source if (source / "manifest.json").exists() else path
    folder = evaluation_dir(owner, identity(path), True)
    info = protocol(source, profile)
    save(folder / "protocol.json", info)
    save(
        path / "evaluation.json",
        {"run": identity(owner), "evaluation": identity(path)},
    )
    original = evaluation_dir(previous, identity(previous))
    if (
        previous != path
        and (original / "base.json").exists()
        and read(original / "protocol.json") == info
        and request["action"] != "fresh"
    ):
        rows = read(original / "base.json")
        if not valid_baseline(rows, info):
            raise ValueError("Incomplete baseline")
        save(folder / "base.json", rows)
        emit(path, "base", reused=identity(previous), baseline_digest=digest(rows))
    else:
        stage(path, source, folder, "base")
    if request["action"] == "baseline":
        return {"baseline": identity(path)}
    if source == path:
        stage(path, source, folder, "training")
    checkpoint_hash = read(file(source, "training.json"))["candidate_digest"]
    if candidate_digest(file(source, "candidate")) != checkpoint_hash:
        raise ValueError("Saved candidate changed; refusing comparison")
    save(
        folder / "candidate.json", {"run": identity(source), "digest": checkpoint_hash}
    )
    stage(path, source, folder, "sft")
    emit(path, "comparison")
    persist(folder, read(folder / "base.json") + read(folder / "sft.json"), info)
    return {"evaluation": identity(path)}


def smoke(path: Path) -> Row:
    """Deterministic offline browser/CLI replay with explicit synthetic labeling."""
    info = {"profile": "smoke", "ids": [1, 2, 3], "attempts": 1}
    emit(path, "base", status="running", detail="Synthetic • no training or inference")
    for i in range(1, 11):
        check_cancel(path)
        emit(path, "training", step=i, total=10, loss=2 / (1 + i / 3))
        if i % 2 == 0:
            emit(path, "training", step=i, total=10, eval_loss=2 / (1 + i / 4))
        time.sleep(0.25)
    rows = [
        {
            "role": k,
            "task_id": i,
            "attempt": 0,
            "passed": n,
            "total": 4,
            "protocol": digest(info),
        }
        for k, values in [("base", [1, 3, 2]), ("sft", [3, 2, 2])]
        for i, n in enumerate(values, 1)
    ]
    persist(evaluation_dir(path, identity(path), True), rows, info)
    save(
        path / "evaluation.json", {"run": identity(path), "evaluation": identity(path)}
    )
    return {"evaluation": identity(path)}


def execute(path: Path) -> None:
    """Serialize local jobs and record terminal state even on exceptions."""
    from gradient_gym.artifacts.analytics import seal_evaluation
    from gradient_gym.artifacts.writer import ExperimentWriter

    writer = ExperimentWriter.attach(path)
    request = read(path / "request.json")
    recipe = Recipe.model_validate(request["recipe"])
    try:
        writer.start()
        writer.log_config(request["recipe"])
        save(
            path / "config/overrides.json",
            {
                "profile": request["profile"],
                "action": request["action"],
                "max_steps": 10 if request["profile"] == "quick" else None,
                "eval_steps": 2
                if request["profile"] == "quick"
                else recipe.training.eval_steps,
            },
        )
        with (ROOT / ".worker.lock").open("a") as lock:
            if request["profile"] != "smoke":
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            check_cancel(path)
            result = (
                smoke(path)
                if request["profile"] == "smoke"
                else run_real(path, request, recipe)
            )
        if (path / "evaluation.json").exists():
            parent = run_path(read(path / "evaluation.json")["run"])
            if (parent / "manifest.json").exists():
                seal_evaluation(parent, evaluation_dir(parent, identity(path)))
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
