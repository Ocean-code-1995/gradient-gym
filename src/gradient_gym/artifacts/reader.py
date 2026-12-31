"""Read portable records without opening a training runtime."""

from datetime import UTC, datetime
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from .events import events
from .layout import ROOT, component, discover, evaluation_dir, identity, locate
from .manifest import fingerprint, load_manifest
from .metrics import metric_table
from .serialization import Row, read


def verify(path: Path) -> list[str]:
    """Return paths of missing or modified files."""
    record = load_manifest(path)
    if record.status == "running":
        raise ValueError("Run not yet sealed")
    errors = []
    for entry in record.artifacts:
        f = component(path, entry.path)
        if (
            not f.is_file()
            or f.stat().st_size != entry.size_bytes
            or fingerprint(f) != entry.sha256
        ):
            errors.append(entry.path)
    return errors


def bound(value: str) -> datetime:
    """Interpret naive filter dates as UTC."""
    t = datetime.fromisoformat(value)
    return t if t.tzinfo else t.replace(tzinfo=UTC)


class ExperimentReader:
    """Discover portable runs and read their recorded outputs without inference.

    Reading a table does not check its digest. Call verify before relying on
    sealed artifacts or their linked evaluations.

    Args:
        root_dir: Namespace in which to resolve full run IDs across UTC dates.
    """

    def __init__(self, root_dir: Path | str = ROOT) -> None:
        self.root = Path(root_dir).expanduser().resolve()

    def get_run(self, run_id: str) -> Row:
        """Return the validated manifest."""
        return self.describe(locate(run_id, self.root))

    def describe(self, path: Path) -> Row:
        """Project a known path without rescanning all experiments."""
        return load_manifest(path).model_dump(mode="json")

    def list_runs(
        self,
        experiment: str | None = None,
        method: str | None = None,
        status: str | None = None,
        created_after: str | None = None,
        created_before: str | None = None,
    ) -> list[Row]:
        """Filter on creation timestamps in a half-open UTC interval."""
        result = []
        for path in discover(self.root):
            item = self.describe(path)
            if experiment and item["experiment"] != experiment:
                continue
            if status and item["status"] != status:
                continue
            if method and item["metadata"].get("training", {}).get("method") != method:
                continue
            when = item["created_at"]
            if created_after and (not when or bound(when) < bound(created_after)):
                continue
            if created_before and (not when or bound(when) >= bound(created_before)):
                continue
            result.append(item)
        return sorted(result, key=lambda r: r["created_at"] or "", reverse=True)

    def list_experiments(self) -> list[str]:
        """List unique display names."""
        return sorted({r["experiment"] for r in self.list_runs()})

    def verify(self, run_id: str) -> list[str]:
        """Check the sealed run inventory and its linked and local evaluations.

        Returns:
            Missing or modified paths and detected identity problems. An empty
            list means the checked inventories match, not that a model is eligible.

        Raises:
            ValueError: If a required record is still running or incompatible.
        """
        path = locate(run_id, self.root)
        errors = verify(path)
        reference = component(path, "evaluation.json")
        if reference.exists():
            try:
                ref = read(reference)
                folder = evaluation_dir(
                    locate(ref["run"], self.root), ref["evaluation"]
                )
                linked = load_manifest(folder)
                if linked.run_id != ref["run"] or linked.evaluation_id != identity(
                    path
                ):
                    errors.append("evaluation identity mismatch")
                if ref["run"] != identity(path):
                    errors.extend("evaluation/" + name for name in verify(folder))
            except (ValueError, OSError, KeyError):
                errors.append("missing or invalid evaluation")
        for f in path.glob("evaluations/*/*/manifest.json"):
            child = component(path, str(f.relative_to(path))).parent
            if load_manifest(child).run_id != identity(path):
                errors.append(str(child.relative_to(path)))
            errors.extend(str(child.relative_to(path) / name) for name in verify(child))
        return errors

    def read_resources(self, run_id: str, seconds: int = 0) -> Row:
        """Read a bounded local resource window without contacting the provider."""
        from .telemetry import resources

        return resources(locate(run_id, self.root), seconds)

    def optimization(self, run_id: str) -> Row:
        """Return bounded gradient summaries for a single rooted run."""
        from .optimization import observations

        return observations(locate(run_id, self.root))

    def read_metrics(self, run_id: str) -> pa.Table:
        """Read sealed Parquet when available, otherwise project journal events.

        Training and validation can share an optimizer step. Missing observations
        are not zeros; a projected row count is not a journal cursor.
        """
        path = locate(run_id, self.root)
        f = component(path, "training/metrics.parquet")
        if load_manifest(path).status != "running" and f.exists():
            return pq.read_table(f)
        return metric_table(events(path))

    def read_task_scores(self, run_id: str, evaluation_id: str) -> pa.Table:
        """Read per-task scores for one paired child, without verifying hashes.

        Args:
            run_id: Run that owns the evaluation directory.
            evaluation_id: Full child ID, independent of its creation date.

        Raises:
            FileNotFoundError: If the child or table is absent. Aggregate course
                reports do not provide local task rows.
        """
        folder = evaluation_dir(locate(run_id, self.root), evaluation_id)
        return pq.read_table(component(folder, "task_scores.parquet"))
