"""Compare saved candidates directly, independently of base-relative reports."""

from math import ceil
from pathlib import Path

from gradient_gym.artifacts.layout import component, locate
from gradient_gym.artifacts.manifest import fingerprint, load_manifest
from gradient_gym.artifacts.storage import Row, digest
from gradient_gym.evaluation.comparison.paired import compare

from .evidence import resolve_evidence
from .history import details
from .observations import observations


def direct(
    reference: list[Row], candidate: list[Row], protocol: Row, draws: int = 5000
) -> Row:
    """Assign reference scores to the comparator slot in the existing paired engine."""
    paired = [
        {**r, "role": role}
        for rows, role in ((reference, "base"), (candidate, "sft"))
        for r in rows
        if r["role"] == "sft"
    ]
    result = compare(paired, protocol, draws)
    return {
        k: result[k]
        for k in (
            "gain_pp",
            "interval_pp",
            "better",
            "worse",
            "tied",
            "bootstrap_seed",
            "bootstrap_draws",
            "verdict",
        )
    }


def _metrics(job: Path) -> Row:
    row = details(job)
    recipe = row.get("resolved") or row["recipe"]
    training = recipe["training"]
    mask = training.get("selection", {})
    policy = mask.get("policy", mask)
    perf = row.get("training", {})
    adapter = row.get("adapter", {})
    strategy = policy.get("strategy", "full")
    trainable = mask.get("trainable", perf.get("parameters"))
    label = strategy.title()
    if strategy == "lora":
        label = f"LoRA r{mask['rank']}"
        trainable = None
        if (
            not mask.get("fingerprint")
            or adapter.get("fingerprint") != mask["fingerprint"]
        ):
            adapter = {}
        else:
            trainable = adapter.get("trainable")
    remote = row.get("remote", {})
    cost = None
    if remote.get("elapsed_seconds") is not None and remote.get("hourly") is not None:
        cost = ceil(remote["elapsed_seconds"] / 60) * remote["hourly"] / 60
    peak = perf.get("peak_bytes")
    return {
        "strategy": label,
        "run_id": row["id"],
        "config": {
            "model": recipe["model"],
            "data": recipe["data"],
            "training": {
                **training,
                "selection": {**policy, "mask": mask.get("mask"), "id": mask.get("id")},
            },
            "profile": row["profile"],
            "device": row.get("device"),
            "gpu": remote.get("sku"),
        },
        "objective": digest([training["method"], training["loss"]]),
        "metrics": {
            "seconds": perf.get("seconds"),
            "peak": None if peak is None else peak / 2**30,
            "estimate": cost,
            "throughput": perf.get("throughput_samples_per_second"),
            "parameters": trainable,
            "export_seconds": adapter.get("export_seconds"),
            "adapter_mb": adapter["adapter_bytes"] / 1e6
            if adapter.get("adapter_bytes")
            else None,
            "merged_mb": adapter["merged_weight_bytes"] / 1e6
            if adapter.get("merged_weight_bytes")
            else None,
        },
        "series": [
            {
                k: e[k]
                for k in (
                    "step",
                    "loss",
                    "eval_loss",
                    "grad_norm",
                    "learning_rate",
                    "clip_limit",
                    "above_limit",
                )
                if k in e
            }
            for e in row["events"]
            if e.get("stage") == "training"
            and "step" in e
            and any(
                k in e
                for k in (
                    "loss",
                    "eval_loss",
                    "grad_norm",
                    "learning_rate",
                    "clip_limit",
                )
            )
        ],
    }


def contrasts(root: Path, keys: list[str], draws: int = 5000) -> Row:
    """Return reference-first comparisons with exportable source provenance."""
    if not 2 <= len(keys) <= 32 or len(set(keys)) != len(keys):
        raise ValueError("Select 2–32 distinct runs")
    results: list[Row] = []
    baseline: list[Row] = []
    parents = set()
    for key in keys:
        job = locate(key, root)
        manifest = load_manifest(job)
        parent = (
            manifest.parent_run
            if manifest.metadata.get("action") in {"evaluate", "fresh"}
            else key
        )
        if not parent or parent in parents:
            raise ValueError("Choose one evaluation per training run")
        parents.add(parent)
        row: Row = {
            "id": key,
            "status": manifest.status,
            "reason": "No completed evaluation",
        }
        results.append(row)
        try:
            owner = locate(parent, root)
            if load_manifest(owner).experiment_id != manifest.experiment_id:
                raise ValueError("Invalid parent")
            summary = details(job)
            design = summary.get("design")
            if design:
                candidate = design["candidate"]
                if candidate.get("group"):
                    if candidate["id"] != manifest.parent_run:
                        raise ValueError("Invalid candidate link")
                    owner = locate(candidate["id"], root)
                    row.update(_metrics(owner))
                else:
                    row.update(
                        strategy=candidate["label"],
                        config={
                            "model": {
                                "name": candidate["model"],
                                "revision": candidate["revision"],
                            }
                        },
                        metrics={},
                        series=[],
                    )
            else:
                row.update(_metrics(owner))
            if manifest.status != "succeeded" or not (job / "evaluation.json").exists():
                continue
            evidence, folder = resolve_evidence(job)
            if design:
                from .comparison_lineage import archived_design

                archived_design(job, folder)
            elif load_manifest(folder).run_id != parent:
                raise ValueError("Wrong parent")

            row["metrics"]["reward"] = evidence.sft
            if evidence.source == "aggregate":
                row["reason"] = "Course summary only"
                continue
            from gradient_gym.artifacts.storage import read

            protocol = read(component(folder, "protocol.json"))
            rows = observations(job)
            row.update(
                protocol=digest(protocol),
                source=fingerprint(component(folder, "attempts.parquet")),
                task_ids=protocol["ids"],
            )
            if key == keys[0]:
                baseline = rows
                row["reason"] = "Reference"
            elif not baseline:
                row["reason"] = "Reference lacks verified attempts"
            elif row["config"]["model"] != results[0]["config"]["model"]:
                row["reason"] = "Different starting model or revision"
            elif row["protocol"] != results[0]["protocol"]:
                row["reason"] = "Different evaluation protocol"
            else:
                row["reason"] = "Incompatible test counts"
                row["paired"] = direct(baseline, rows, protocol, draws)
                row["reason"] = None
        except (KeyError, TypeError, AttributeError, OSError, ValueError):
            row["reason"] = "Damaged or incompatible evidence"
    return {"reference": keys[0], "method": "paired-task-v1", "rows": results}
