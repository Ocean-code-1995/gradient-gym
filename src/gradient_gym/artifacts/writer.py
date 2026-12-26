"""Single-owner lifecycle for local experiment records."""

import os
import shutil
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from types import TracebackType
from typing import Any

import yaml

from .analytics import export, seal_evaluation
from .events import emit, events, refresh_journal
from .fingerprints import candidate_digest
from .layout import (
    ROOT,
    component,
    evaluation_dir,
    exclusive,
    file,
    locate,
    reserve,
    slug,
)
from .manifest import Manifest, inventory, load_manifest, provenance
from .redaction import redact
from .serialization import Row, atomic_text, read, save


class ExperimentWriter:
    """Reserve a unique run on construction. Context exit seals its inventory."""

    def __init__(
        self,
        experiment: str,
        run_name: str = "run",
        *,
        root_dir: Path | str = ROOT,
        seed: int | None = None,
        tags: list[str] | None = None,
        key: str | None = None,
        now: datetime | None = None,
        parent_run: str | None = None,
    ) -> None:
        self.run_id = uuid.UUID(key).hex if key else uuid.uuid4().hex
        self.root = Path(root_dir).expanduser().resolve()
        stamp = now or datetime.now(UTC)
        if stamp.utcoffset() is None:
            raise ValueError("Expected aware time")
        stamp = stamp.astimezone(UTC)
        base = component(self.root, slug(experiment))
        slug(run_name)
        with exclusive(self.root):
            try:
                locate(self.run_id, self.root)
            except FileNotFoundError:
                pass
            else:
                raise FileExistsError("Run already registered")
            info = component(base, "experiment.json")
            if not info.exists():
                save(
                    info,
                    {
                        "schema_version": "1.0",
                        "experiment_id": uuid.uuid4().hex,
                        "name": redact(experiment),
                        "created_at": stamp.isoformat(),
                    },
                )
                atomic_text(
                    base / "README.md",
                    f"# {redact(experiment)}\n\nRuns and comparisons are grouped by UTC creation date.\n",
                )
            group = read(info)
            if group["name"] != redact(experiment):
                raise ValueError("Experiment slug already in use")
            self.path = reserve(component(base, "runs"), stamp, run_name, self.run_id)
            record = Manifest(
                run_id=self.run_id,
                created_at=stamp,
                experiment_id=group["experiment_id"],
                experiment=group["name"],
                run_name=redact(run_name),
                tags=redact(tags or []),
                parent_run=parent_run,
                metadata={"seed": seed},
            )
            save(self.path / "manifest.json", record.model_dump(mode="json"))
            (self.path / ".live").mkdir(mode=0o700)
        self.clock = time.monotonic()

    @classmethod
    def attach(cls, path: Path) -> "ExperimentWriter":
        """Attach the coordinating subprocess to an existing reservation."""
        obj = cls.__new__(cls)
        obj.path = path
        obj.root = path.parents[3]
        obj.run_id = load_manifest(path).run_id
        obj.clock = time.monotonic()
        return obj

    def start(self) -> None:
        """Capture provenance in the executing process."""
        record = self._open()
        record.started_at = datetime.now(UTC)
        save(self.path / "manifest.json", record.model_dump(mode="json"))
        provenance(self.path)

    def _open(self) -> Manifest:
        record = load_manifest(self.path)
        if record.status != "running":
            raise ValueError("Run already sealed")
        return record

    def __enter__(self) -> "ExperimentWriter":
        self.start()
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        if error is None:
            self.finish("succeeded")
            return
        try:
            self.finish(
                "cancelled"
                if isinstance(error, (InterruptedError, KeyboardInterrupt))
                else "failed",
                error=str(error),
            )
        except Exception as exc:
            error.add_note(f"Also failed to finalize: {exc}")

    def _log(self, name: str, data: Row) -> None:
        self._open()
        save(component(self.path, name), redact(data))

    def log_config(self, config: Row) -> None:
        """Write the sanitized request and its effective settings."""
        self._open()
        atomic_text(self.path / "config/requested.yaml", yaml.safe_dump(redact(config)))
        self._log("config/resolved.json", config)

    def log_environment(self, data: Row) -> None:
        """Record measured execution environment."""
        self._log("environment/runtime.json", data)

    def log_model(self, data: Row) -> None:
        """Record model revision and training parameters."""
        self._log("training/parameters.json", data)

    def log_dataset(self, data: Row) -> None:
        """Record data provenance, without raw examples."""
        self._log("data/dataset.json", data)

    def log_split(self, data: Row) -> None:
        """Record deterministic group assignments."""
        self._log("data/split.json", data)

    def log_metrics(self, stage: str, step: int, **values: Any) -> None:
        """Record a sparse observation. Pass event_id for retry deduplication."""
        if type(step) is not int or step < 0:
            raise ValueError("Expected nonnegative step")
        emit(self.path, stage, step=step, **values)

    def register_checkpoint(self, checkpoint_path: Path) -> None:
        """Copy a verified checkpoint without taking ownership of its source."""
        self._open()
        key = candidate_digest(checkpoint_path)
        dest = file(self.path, "candidate")
        shutil.copytree(checkpoint_path, dest)
        if candidate_digest(dest) != key:
            raise ValueError("Checkpoint mismatch")
        self._log("checkpoints/manifest.json", {"digest": key, "retained": True})

    def log_evaluation(self, evaluation: Row) -> str:
        """Validate paired observations and publish a child evaluation."""
        from gradient_gym.evaluation.comparison.paired import persist

        self._open()
        key = uuid.uuid4().hex
        folder = evaluation_dir(self.path, key, True)
        persist(folder, evaluation["attempts"], evaluation["protocol"])
        seal_evaluation(self.path, folder)
        return key

    def log_comparison(self, data: Row) -> None:
        """Record an externally computed summary with its source identity."""
        self._log("reports/comparison.json", data)

    def finish(self, status: str, **values: Any) -> None:
        """Apply retention only to generated files and publish manifest last."""
        path = self.path
        record = load_manifest(path)
        if record.status == status:
            return
        self._open()
        if status not in {"succeeded", "failed", "cancelled", "interrupted"}:
            raise ValueError("Invalid terminal state")
        req = read(path / "request.json") if (path / "request.json").exists() else {}
        recipe = req.get("recipe", {})
        keep = recipe.get("artifacts", {}).get("save", {})
        if not keep.get("prepared_dataset", True) and req.get("action") != "prepare":
            file(path, "prepared.json").unlink(missing_ok=True)
        if not keep.get("checkpoints", True) and file(path, "candidate").is_dir():
            shutil.rmtree(file(path, "candidate"))
        resolved = file(path, "resolved.json")
        if resolved.exists():
            cfg = redact(read(resolved))
            atomic_text(path / "config/resolved.yaml", yaml.safe_dump(cfg))
            record.metadata.update(
                {
                    k: cfg[k]
                    for k in ("model", "training", "data", "execution")
                    if k in cfg
                }
            )
        record.metadata.update(
            redact(
                {
                    "action": req.get("action", "import"),
                    "profile": req.get("profile"),
                    "retention": keep,
                    **values,
                }
            )
        )
        record.completed_at = datetime.now(UTC)
        record.duration_seconds = (
            None
            if status == "interrupted" or not self.clock
            else time.monotonic() - self.clock
        )
        record = Manifest.model_validate({**record.model_dump(), "status": status})
        current = events(path, internal=True)
        if (
            current
            and current[-1].get("status")
            in {"succeeded", "cancelled", "failed", "interrupted"}
            and current[-1]["status"] != status
        ):
            raise ValueError("Pending publication; retry with original status")
        if not current or current[-1].get("status") != status:
            emit(
                path,
                {"succeeded": "complete", "failed": "error"}.get(status, status),
                status=status,
                **values,
            )
        rows = refresh_journal(path, final=True)
        export(path, record, rows)
        record.artifacts = inventory(path)
        save(path / "manifest.json", record.model_dump(mode="json"))


def write_experiment(
    *, config: Row, metrics: list[Row], evaluation: Row | None = None, **kwargs: Any
) -> str:
    """Import completed observations, returning their new local run ID."""
    with ExperimentWriter(**kwargs) as writer:
        writer.log_config(config)
        for point in metrics:
            writer.log_metrics(**point)
        if evaluation is not None:
            writer.log_evaluation(evaluation)
    return writer.run_id


def recover(path: Path) -> str:
    """Retry publication after the local process group has exited."""
    record = load_manifest(path)
    if record.status != "running":
        return record.status
    with exclusive(path.parents[3]):
        pid = read(file(path, "pid.json"))
        if type(pid) is not int or pid <= 1:
            raise ValueError("Invalid worker identity")
        try:
            os.killpg(pid, 0)
        except ProcessLookupError:
            pass
        else:
            raise ValueError("Worker or a stage is still running")
        rows = events(path, internal=True)
        last = rows[-1] if rows else {}
        status = last.get("status")
        writer = ExperimentWriter.attach(path)
        writer.clock = 0
        if status in {"succeeded", "failed", "cancelled", "interrupted"}:
            writer.finish(
                status,
                **{
                    k: v
                    for k, v in last.items()
                    if k not in {"id", "time", "version", "stage", "run_id", "status"}
                },
            )
        else:
            status = "interrupted"
            writer.finish(status, error="Worker exited before finalization")
        return str(status)
