"""Single-owner lifecycle for local experiment records."""

import fcntl
import os
import shutil
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from types import TracebackType
from typing import Any, TypedDict

import yaml

from .analytics import export, seal_evaluation
from .events import emit, events, refresh_journal
from .events.store import TERMINAL
from .finalization import prepare_manifest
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


class EvaluationPayload(TypedDict):
    """Pair a scoring protocol with its recorded attempts for publication.

    The comparison layer checks version-specific fields and pairing at runtime.
    """

    protocol: Row
    attempts: list[Row]


def validate_identity(root: Path, experiment: str, run_name: str) -> None:
    """Check group collisions and label syntax without reserving a run."""
    try:
        base = component(root, slug(experiment))
        slug(run_name)
    except ValueError as exc:
        raise ValueError(f"Experiment or run name: {exc}") from exc
    path = component(base, "experiment.json")
    if path.exists() and read(path)["name"] != redact(experiment):
        raise ValueError(
            "Experiment slug already in use. Select the existing group or rename it."
        )


class ExperimentWriter:
    """Own one local run from reservation through terminal publication.

    Construction reserves a dated directory. Context entry captures provenance;
    exit attempts to seal success, cancellation or failure. An error may leave
    files on disk: the terminal manifest, not directory existence, marks completion.

    Args:
        experiment: Display name used to group runs.
        run_name: Label for the dated directory.
        root_dir: Storage namespace shared with ExperimentReader.
        seed: Optional experiment seed for provenance.
        tags: Optional labels for discovery.
        key: Caller-supplied UUID or None to generate a new run identity.
        now: Optional timezone-aware creation time, normalized to UTC.
        parent_run: Source run ID for derived work, if applicable.
    """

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
        with exclusive(self.root):
            validate_identity(self.root, experiment, run_name)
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
        """Capture provenance and return the reserved writer."""
        self.start()
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        """Attempt terminal publication without suppressing the original exception."""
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

    def log_optimization(self, values: Row) -> None:
        """Bind a worker capture to this open run."""
        from .optimization import Frame, record

        frame = Frame.model_validate(values)
        if frame.run_id != self.run_id:
            raise ValueError("Wrong attempt")
        self._open()
        record(self.path, frame)

    def log_metrics(self, stage: str, step: int, **values: Any) -> None:
        """Append measured values without filling missing metrics with zeros.

        Step is an optimizer position, not an event ID. Supply a stable event_id
        when retrying the same observation within a stage and attempt.
        """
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

    def log_evaluation(self, evaluation: EvaluationPayload) -> str:
        """Publish paired results as a child of the open experiment run.

        Persist the attempts and protocol, compute the report and seal the
        child inventory. No model inference runs here.

        Args:
            evaluation: Shared protocol and recorded base and SFT attempts.

        Returns:
            Child ID to pass with the parent run ID to
            ExperimentReader.read_task_scores.

        Raises:
            ValueError: If comparison rejects missing or incompatible pairs.
        """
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
        """Apply retention and publish the terminal manifest last.

        An identical completed status is a no-op. If publication stopped after
        the terminal event, retry with its original status. Earlier writes and
        retention decisions are not rolled back on failure.
        """
        path = self.path
        if status not in TERMINAL:
            raise ValueError("Invalid terminal state")
        if load_manifest(path).status == status:
            return
        with component(path, ".live/finish.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if load_manifest(path).status != status:
                self._publish(status, values)

    def _publish(self, status: str, values: Row) -> None:
        path = self.path
        record = self._open()
        current = events(path, internal=True)
        if current and current[-1].get("status") in TERMINAL:
            if current[-1]["status"] != status:
                raise ValueError("Pending publication; retry with original status")
            values = _terminal_values(current[-1])
        else:
            emit(
                path,
                {"succeeded": "complete", "failed": "error"}.get(status, status),
                status=status,
                **values,
            )
        record = prepare_manifest(path, record, status, values, self.clock)
        rows = refresh_journal(path, final=True)
        from .optimization import seal
        from .telemetry import export_resources

        seal(path)
        export_resources(path)
        export(path, record, rows)
        record.artifacts = inventory(path)
        save(path / "manifest.json", record.model_dump(mode="json"))


def write_experiment(
    *,
    config: Row,
    metrics: list[Row],
    evaluation: EvaluationPayload | None = None,
    **kwargs: Any,
) -> str:
    """Import completed observations, returning their new local run ID."""
    with ExperimentWriter(**kwargs) as writer:
        writer.log_config(config)
        for point in metrics:
            writer.log_metrics(**point)
        if evaluation is not None:
            writer.log_evaluation(evaluation)
    return writer.run_id


def _terminal_values(row: Row) -> Row:
    return {
        k: v
        for k, v in row.items()
        if k not in {"id", "time", "version", "stage", "run_id", "status"}
    }


def recover(path: Path) -> str:
    """Finalize an abandoned local reservation without restarting training.

    Return the sealed status, retry the recorded terminal event or mark an
    unfinished run interrupted. Refuse recovery while its process group lives.
    """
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
        if status in TERMINAL:
            writer.finish(status)
        else:
            status = "interrupted"
            writer.finish(status, error="Worker exited before finalization")
        return str(status)
