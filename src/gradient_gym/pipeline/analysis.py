"""Select compatible evaluations before publishing a new comparison."""

from dataclasses import dataclass
from pathlib import Path

from gradient_gym.artifacts.comparisons import publish_comparison
from gradient_gym.artifacts.layout import locate
from gradient_gym.artifacts.manifest import Manifest, fingerprint, load_manifest
from gradient_gym.artifacts.reader import verify
from gradient_gym.artifacts.storage import Row, digest
from gradient_gym.evaluation.comparison.paired import DEFAULT_DRAWS, replay

from .history import evaluation_path


@dataclass(frozen=True)
class ReplaySource:
    """Verified job and evaluation folder with the original checkpoint identity."""

    experiment_dir: Path
    record: Manifest
    parent: str
    folder: Path


def _select(root: Path, keys: list[str]) -> list[ReplaySource]:
    if not 1 <= len(keys) <= 32:
        raise ValueError("Choose 1–32 completed evaluations")
    sources: list[ReplaySource] = []
    parents = set()
    for key in keys:
        job = locate(key, root)
        record = load_manifest(job)
        if record.status != "succeeded" or not (job / "evaluation.json").exists():
            raise ValueError("Choose completed paired evaluations")
        folder = evaluation_path(job)
        child = load_manifest(folder)
        parent = (
            record.parent_run
            if record.metadata.get("action") in {"evaluate", "fresh"}
            else record.run_id
        )
        if not parent or child.status != "succeeded":
            raise ValueError("Damaged evaluation or invalid lineage")
        if parent in parents:
            raise ValueError("Choose one evaluation per trained run")
        parents.add(parent)
        if (
            child.evaluation_id != record.run_id
            or child.run_id != parent
            or child.experiment_id != record.experiment_id
            or verify(folder)
        ):
            raise ValueError("Damaged evaluation or invalid lineage")
        sources.append(ReplaySource(job.parents[2], record, parent, folder))
    return sources


def analyze(root: Path, keys: list[str], draws: int = DEFAULT_DRAWS) -> Row:
    """Replay verified paired evaluations into a separate comparison record.

    Compute every result before reserving output. The requested resample
    count changes the analysis, not inference or the original evaluation.
    """
    sources = _select(root, keys)
    first = sources[0]
    results: list[Row] = []
    group = None
    for source in sources:
        record, folder, parent = source.record, source.folder, source.parent
        result = replay(folder, draws)
        signature = (record.experiment_id, digest(result["protocol"]))
        if group and group != signature:
            raise ValueError("Different experiment or evaluation protocol")
        group = signature
        results.append(
            {
                "run_id": parent,
                "evaluation_id": record.run_id,
                "name": record.run_name,
                "attempts_sha256": fingerprint(folder / "attempts.parquet"),
                **{
                    k: result[k]
                    for k in ("sft", "base", "gain_pp", "interval_pp", "verdict")
                },
            }
        )
    profile = result["protocol"]["profile"]
    seed = result["bootstrap_seed"]
    metadata = {
        "draws": draws,
        "seed": seed,
        "origin": "replay",
        "protocol": signature[1],
        "profile": profile,
        "analysis_sha256": fingerprint(
            Path(__file__).parents[1] / "evaluation/comparison/paired.py"
        ),
    }
    report = _render_report(results, profile, draws, seed)
    return publish_comparison(
        root, first.experiment_dir, first.record, keys, results, metadata, report
    )


def _render_report(results: list[Row], profile: str, draws: int, seed: int) -> str:
    lines = [
        f"# {profile} · paired comparisons",
        "",
        f"{draws:,} bootstrap draws · seed {seed} · task uncertainty conditional on each checkpoint pair. Not a test between runs.",
        "",
        "Evaluation | Reference | Candidate | Gain (pp) | 95% CI (pp) | Verdict",
        "---|---:|---:|---:|---|---",
    ]
    for row in results:
        lo, hi = row["interval_pp"]
        lines.append(
            f"{row['evaluation_id']} | {row['base']:.2%} | {row['sft']:.2%} | {row['gain_pp']:+.2f} | [{lo:.2f}, {hi:.2f}] | {row['verdict']}"
        )
    return "\n".join(lines) + "\n"
