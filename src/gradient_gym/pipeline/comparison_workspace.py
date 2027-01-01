"""Resolve two pinned checkpoints against local archives without contacting providers."""

from datetime import datetime
from pathlib import Path

from pydantic import Field

from gradient_gym.analysis.engine import sign_p
from gradient_gym.analysis.settings import Options, Statistics
from gradient_gym.artifacts.layout import component, discover, file, locate
from gradient_gym.artifacts.manifest import fingerprint, load_manifest
from gradient_gym.artifacts.redaction import redact
from gradient_gym.artifacts.storage import Row, digest
from gradient_gym.artifacts.telemetry import resources

from .benchmark_models import classify, resolve_model
from .comparison_lineage import archived_design
from .contrasts import _metrics
from .eligibility import _sealed_json
from .evidence import verified_source
from .failure_analysis import breakdown
from .history import comparison_summary, details
from .observations import observations
from .statistics import statistics_report


class Comparison(Options):
    """Select two root-local identities and optionally disambiguate saved reports."""

    reference: str = Field(min_length=1, max_length=256)
    candidate: str = Field(min_length=1, max_length=256)
    evaluation: str | None = Field(default=None, pattern="^[0-9a-f]{32}$")
    statistics: Statistics = Statistics()


def _key(item: Row) -> str:
    return item["id"] if item.get("group") else item["model"] + "@" + item["revision"]


def _portable(value: object) -> object:
    if isinstance(value, dict):
        return {k: _portable(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_portable(v) for v in value]
    if isinstance(value, str) and (
        value.startswith(("/", "~", "file:", ".")) or ":\\" in value
    ):
        return "[local path]"
    return value


def _snapshot(root: Path, item: Row) -> Row:
    if not item.get("group"):
        return {
            "config": {"model": {"name": item["model"], "revision": item["revision"]}},
            "metrics": {},
            "series": [],
        }
    path = locate(item["id"], root)
    rec = load_manifest(path)
    inventory = {a.path: a.sha256 for a in rec.artifacts}

    def intact(name: str) -> bool:
        target = component(path, name)
        return (
            name in inventory
            and target.is_file()
            and fingerprint(target) == inventory[name]
        )

    result = _metrics(path)
    result["run_id"] = rec.run_id
    if not intact("logs/events.jsonl"):
        result["series"] = []
    row = details(path)
    remote = row.get("remote", {})
    cfg = remote.get("recipe") or row.get("resolved") or row["recipe"]
    selection = cfg["training"].get("selection", {})
    split = file(path, "split-manifest.json")
    if split.exists():
        data = _sealed_json(path, split, rec)
        if data.get("assignments"):
            result["split"] = digest([data.get("source_hash"), data["assignments"]])
    result["metrics"].update(
        mean=row["training"].get("loss"),
        total=item["parameters"],
        parameters=item.get("trained")
        or selection.get("trainable")
        or result["metrics"]["parameters"],
    )
    result["config"].update(
        seed=cfg["experiment"]["seed"],
        revision=item["revision"],
        split=result.get("split"),
        counts=row.get("split"),
        step_zero=any(p["step"] == 0 and "eval_loss" in p for p in result["series"]),
        device=row.get("device"),
        runtime=remote.get("image"),
        environment=remote.get("environment"),
        trainable=result["metrics"]["parameters"],
    )
    for part in ("model", "data", "training"):
        result["config"][part] = (
            cfg[part]
            if part != "training"
            else {
                **cfg[part],
                "selection": selection.get("policy", selection)
                | {"mask": selection.get("mask"), "id": selection.get("id")},
            }
        )
    result["config"] = _portable(redact(result["config"]))
    result["dataset"] = digest(cfg["data"])
    result["objective"] = digest(
        [cfg["training"][k] for k in ("method", "loss", "max_length")]
    )
    result["start"] = remote.get("started_at")
    result["duration"] = remote.get("elapsed_seconds")
    result["window"] = {
        e["kind"]: datetime.fromisoformat(e["observed_at"]).timestamp()
        for e in row["events"]
        if e.get("kind") in ("optimization_started", "optimization_completed")
        and e.get("observed_at")
    }
    try:
        result["resources"] = (
            resources(path)
            if intact("telemetry/resources.parquet")
            and intact("telemetry/summary.json")
            else None
        )
    except (OSError, ValueError, TypeError, KeyError):
        result["resources"] = None
    return result


def _match(path: Path, items: list[Row]) -> Row | None:
    rec = load_manifest(path)
    if rec.status != "succeeded":
        return None
    req = _sealed_json(path, component(path, "request.json"), rec)
    info = comparison_summary(path, req)
    if not info or info["candidate_id"] not in {
        v for i in items for v in (i["id"], i["model"])
    }:
        return None
    folder, p, course = verified_source(path)
    if course:
        cand = items[1]
        if (
            rec.parent_run != cand["id"]
            or req.get("source") != cand["id"]
            or load_manifest(folder).run_id != cand["id"]
            or not cand.get("group")
            or p["revision"] != cand["revision"]
            or p["repo"] != cand.get("repository")
            or _key(items[0]) != cand["model"] + "@" + cand["base"]
        ):
            return None
        reverse = False
    else:
        design = archived_design(path, folder)
        roles = [design["reference"], design["candidate"]]
        reverse = _key(roles[0]) == _key(items[1])
        if reverse:
            roles.reverse()
        if [_key(i) for i in roles] != [_key(i) for i in items]:
            return None
        for a, b in zip(roles, items, strict=True):
            if any(a.get(k) != b.get(k) for k in ("revision", "model", "repository")):
                raise ValueError("Checkpoint revision mismatch")
    return {
        "id": rec.run_id,
        "date": rec.created_at.isoformat(),
        "profile": info["protocol"],
        "reverse": reverse,
        "aggregate": course,
        "fingerprint": fingerprint(folder / "manifest.json"),
        "protocol": digest(p),
        "scorer": p["scoring_policy"],
        "settings": _portable(
            redact(
                {
                    k: p[k]
                    for k in (
                        "seed",
                        "hardware",
                        "generation",
                        "software",
                        "generation_software",
                        "runtime",
                        "dataset_revision",
                        "scoring_policy",
                        "prompt",
                        "attempts",
                        "tasks",
                    )
                    if k in p
                }
            )
        ),
        "replay": (path / "benchmark.json").exists()
        and "replay_of" in _sealed_json(path, component(path, "benchmark.json"), rec),
    }


def _attempts(path: Path, reverse: bool) -> Row:
    rows = observations(path)
    diagnostics = breakdown(path, include_preview_state=False)
    outcomes = {
        (r["task_id"], r["attempt"], r["role"]): r for r in diagnostics.get("rows", [])
    }
    solved: dict[int, list[int]] = {}
    pairs = []
    for i in range(0, len(rows), 2):
        a, b = rows[i : i + 2]
        if reverse:
            a, b = b, a
        task = a["task_id"]
        counts = solved.setdefault(task, [0, 0])
        entry: Row = {
            "task": task,
            "attempt": a["attempt"],
            "total": a["total"],
            "seed": a.get("seed"),
        }
        for j, r in enumerate((a, b)):
            counts[j] += int(r["passed"] == r["total"])
            outcome = outcomes.get((task, r["attempt"], r["role"]), {})
            entry["c" if j else "r"] = {
                "passed": r["passed"],
                "phase": outcome.get("phase"),
                "outcome": outcome.get("outcome"),
            }
        pairs.append(entry)
    matrix = [0] * 4
    for x, y in solved.values():
        matrix[2 * int(not x) + int(not y)] += 1
    return {
        "pairs": pairs,
        "matrix": matrix,
        "mcnemar": sign_p(matrix[1], matrix[2]),
        "retained": diagnostics.get("retained", False),
    }


def workspace(root: Path, selection: Comparison, *, persist: bool = False) -> Row:
    """Return training even if no directly paired saved evaluation can be verified."""
    items = [resolve_model(root, k) for k in (selection.reference, selection.candidate)]
    if any(not x.get("revision") or x["revision"] == "main" for x in items):
        raise ValueError("Select pinned revisions")
    kind = classify(*items)
    arms = [_snapshot(root, i) for i in items]
    checks = {
        k: (a == b if a and b else None)
        for k in ("objective", "dataset", "split")
        for a, b in [(arms[0].get(k), arms[1].get(k))]
    }
    result: Row = {
        "version": 1,
        "arms": arms,
        "checks": checks,
        "lineage": kind,
        "matches": [],
        "damaged": [],
    }
    from .optimization import spectrum

    if kind == "matched" and all(arm.get("run_id") for arm in arms):
        try:
            if overlay := spectrum(root, arms, checks):
                result["spectrum"] = overlay
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            result["spectrum_unavailable"] = True
    for path in discover(root):
        if not (path / "evaluation.json").exists():
            continue
        try:
            match = _match(path, items)
            if match:
                result["matches"].append(match)
        except (OSError, KeyError, TypeError, ValueError, AttributeError):
            result["damaged"].append(path.name[-8:])
    chosen = [
        m
        for m in result["matches"]
        if not selection.evaluation or m["id"] == selection.evaluation
    ]
    if len(chosen) == 1:
        match = chosen[0]
        path = locate(match["id"], root)
        try:
            extra = {} if match["aggregate"] else _attempts(path, match["reverse"])
            report = statistics_report(
                path,
                selection.statistics,
                reverse=match["reverse"],
                persist=persist,
                solvability=extra.get("matrix"),
            )
            result.update(report=report, **extra)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            if persist:
                raise
            result["damaged"].append(match["id"][:8])
    elif persist:
        raise ValueError("Choose a verified evaluation")
    return result
