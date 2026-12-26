"""Course-style paired task bootstrap; never resample attempts independently."""

from pathlib import Path
from random import Random
from statistics import fmean

from gradient_gym.artifacts.storage import Row, digest, read, save
from gradient_gym.evaluation.scoring import SCORING_POLICY
from gradient_gym.evaluation.seeds import attempt_seed

BOOTSTRAP_SEED = 0
DEFAULT_DRAWS = 5000


def compare(rows: list[Row], protocol: Row, draws_count: int = DEFAULT_DRAWS) -> Row:
    """Compute mean fractional-test gain and 95% paired interval in points."""
    if draws_count not in (5000, 10000):
        raise ValueError("Use 5000 or 10000 bootstrap draws")
    ids = sorted(protocol["ids"])
    repeats = protocol["attempts"]
    if not ids or repeats < 1 or len(set(ids)) != len(ids):
        raise ValueError("Invalid evaluation design")
    scores = {}
    totals: dict[int, int] = {}
    fingerprint = digest(protocol)
    for r in rows:
        if any(
            type(r[k]) is not int for k in ("task_id", "attempt", "passed", "total")
        ):
            raise ValueError("Expected integer task, attempt and test counts")
        if totals.setdefault(r["task_id"], r["total"]) != r["total"]:
            raise ValueError("Different test sets for the same task")
        if "seed" in protocol:
            expected = attempt_seed(protocol["seed"], r["task_id"], r["attempt"])
            if r.get("seed") != expected:
                raise ValueError("Attempt seed mismatch")
        key = (r["role"], r["task_id"], r["attempt"])
        if key in scores or r["protocol"] != fingerprint:
            raise ValueError("Duplicate or incompatible attempt")
        if not 0 <= r["passed"] <= r["total"] or r["total"] <= 0:
            raise ValueError("Invalid test counts")
        scores[key] = r["passed"] / r["total"]
        if r.get("score", scores[key]) != scores[key]:
            raise ValueError("Score does not match test counts")
    if len(scores) != 2 * len(ids) * repeats:
        raise ValueError("Incomplete comparison")
    per = []
    for task in ids:
        try:
            a, b = [
                fmean(scores[role, task, i] for i in range(repeats))
                for role in ("base", "sft")
            ]
        except KeyError as exc:
            raise ValueError("Mismatched attempts") from exc
        per.append({"task_id": task, "base": a, "sft": b, "gain": b - a})
    diffs = [p["gain"] for p in per]
    rng = Random(BOOTSTRAP_SEED)
    draws = sorted(fmean(rng.choices(diffs, k=len(ids))) for _ in range(draws_count))
    lo, hi = draws[draws_count // 40], draws[-draws_count // 40 - 1]
    verdict = "improved" if lo > 0 else "regressed" if hi < 0 else "inconclusive"
    if protocol["profile"] != "development":
        verdict = "diagnostic only"
    return {
        "origin": "synthetic" if protocol["profile"] == "smoke" else "paired",
        "bootstrap_draws": draws_count,
        "bootstrap_seed": BOOTSTRAP_SEED,
        "base": fmean(p["base"] for p in per),
        "sft": fmean(p["sft"] for p in per),
        "gain_pp": 100 * fmean(diffs),
        "interval_pp": [100 * lo, 100 * hi],
        "better": sum(x > 0 for x in diffs),
        "worse": sum(x < 0 for x in diffs),
        "tied": diffs.count(0),
        "tasks": per,
        "verdict": verdict,
        "protocol": protocol,
        "scope": "Exploratory · conditional on this checkpoint pair",
    }


def persist(folder: Path, rows: list[Row], protocol: Row) -> Row:
    """Persist measured attempts and regenerate the user-facing reports from disk."""
    from gradient_gym.artifacts.analytics import parquet
    from gradient_gym.artifacts.storage import atomic_text

    save(folder / "protocol.json", protocol)
    parquet(folder / "attempts.parquet", rows)
    report = replay(folder)
    save(folder / "comparison.json", report)
    lo, hi = report["interval_pp"]
    metric = (
        "Mean fraction of all tests passed (including the shown example)"
        if protocol.get("scoring_policy") == SCORING_POLICY
        else "Mean fraction of tests passed"
    )
    atomic_text(
        folder / "report.md",
        f"""# {protocol["profile"]} · {report["verdict"]}

{report["scope"]}. {metric}. Tasks: {len(protocol["ids"])} · attempts per task: {protocol["attempts"]}.

Base {report["base"]:.2%} → SFT {report["sft"]:.2%}. Gain {report["gain_pp"]:+.2f} pp; paired 95% CI [{lo:.2f}, {hi:.2f}] pp ({report["bootstrap_draws"]:,} draws, seed {report["bootstrap_seed"]}).

Better / worse / tied: {report["better"]} / {report["worse"]} / {report["tied"]}.
""",
    )
    return report


def replay(folder: Path, draws_count: int = DEFAULT_DRAWS) -> Row:
    """Recompute statistics without inference."""
    import pyarrow.parquet as pq

    return compare(
        pq.read_table(folder / "attempts.parquet").to_pylist(),
        read(folder / "protocol.json"),
        draws_count,
    )
