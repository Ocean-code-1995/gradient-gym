"""Recover optional live module frames independently of core job events."""

from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from gradient_gym.artifacts import ExperimentWriter
from gradient_gym.artifacts.optimization import LIMIT, Frame
from gradient_gym.artifacts.storage import Row
from gradient_gym.config.models.diagnostics import OPTIONS, SCALARS, DiagnosticsConfig


def recover(writer: ExperimentWriter, plan: Row, transfers: Any) -> None:
    """Allow only observations authorized by the submitted recipe."""
    if plan.get("stage") != "training":
        return
    policy = DiagnosticsConfig.model_validate(
        plan["recipe"]["training"].get("diagnostics", {})
    )
    if not policy.modules:
        return
    seen = {f.name for f in (writer.path / ".live").glob("gradient-*.json")}
    forbidden = set(OPTIONS) - set(SCALARS) - set(policy.enabled)
    with TemporaryDirectory() as tmp:
        for file in transfers.gradients(plan["bucket"], seen, Path(tmp)):
            if file.stat().st_size > LIMIT:
                continue
            frame = Frame.model_validate_json(file.read_bytes())
            if frame.interval != policy.interval or (
                frame.step and not policy.scheduled(frame.step, frame.total)
            ):
                continue
            if any(t.model_fields_set & forbidden for t in frame.rows):
                continue
            if any(
                (t.zero_denominator and "relative_change" not in policy.enabled)
                or (
                    t.sample_size is not None
                    and (
                        not policy.samples(t.name)
                        or t.sample_seed != policy.sample_seed
                        or t.sample_size > policy.sample_size
                    )
                )
                for t in frame.rows
            ):
                continue
            writer.log_optimization(frame.model_dump(exclude_none=True))


def spearman(xs: list[float], ys: list[float]) -> float | None:
    """Use average ranks for ties; do not infer independent replications."""
    from statistics import correlation

    if len(xs) < 3 or len(set(xs)) < 2 or len(set(ys)) < 2:
        return None

    def ranks(data: list[float]) -> list[float]:
        ordered = sorted(data)
        return [ordered.index(v) + (ordered.count(v) + 1) / 2 for v in data]

    return correlation(ranks(xs), ranks(ys))


def spectrum(root: Path, arms: list[Row], checks: Row) -> Row | None:
    """Join one verified saved Spectrum selection to the matching Full training arm."""
    from statistics import median

    from gradient_gym.artifacts import ExperimentReader
    from gradient_gym.model_analysis.spectrum import reopen
    from gradient_gym.selection.policies import Policy, resolve, stored

    if not all(checks.get(k) for k in ("objective", "dataset", "split")):
        return None
    for i in (0, 1):
        full, other = arms[i]["config"], arms[1 - i]["config"]
        a, b = full["training"], other["training"]
        if (
            a["selection"]["strategy"] != "full"
            or b["selection"]["strategy"] != "spectrum"
        ):
            continue
        if (
            full["model"] != other["model"]
            or full["seed"] != other["seed"]
            or any(
                a[k] != b[k]
                for k in ("batch", "scheduler", "epochs", "learning_rate", "optimizer")
            )
        ):
            return None
        if full["model"].get("parent") or a["method"] != "sft":
            return None
        schedules = [[e["step"] for e in arm["series"] if "loss" in e] for arm in arms]
        if not schedules[0] or schedules[0] != schedules[1]:
            return None
        key = b["selection"]["id"]
        mask = stored(root, key)
        if (
            mask["policy"]["strategy"] != "spectrum"
            or resolve(root, Policy.model_validate(mask["policy"]))["id"] != key
        ):
            return None
        if (
            mask["mask"] != b["selection"]["mask"]
            or mask["policy"]["analysis_id"] != b["selection"]["analysis_id"]
        ):
            return None
        scan = reopen(root, mask["policy"]["analysis_id"])
        if any(
            full["model"][k] != scan["identity"]["model" if k == "name" else k]
            for k in ("name", "revision")
        ):
            return None
        frames = ExperimentReader(root).optimization(arms[i]["run_id"])["frames"]
        maps = [{r["name"]: r for r in f["rows"]} for f in frames if f["step"]]
        if not maps:
            return None
        if any(
            r["family"]
            and (r["name"] not in maps[0] or maps[0][r["name"]]["shape"] != r["shape"])
            for r in scan["modules"]
        ):
            return None
        groups: Row = {}
        for r in scan["modules"]:
            if not r["family"] or "snr" not in r:
                continue
            group = groups.setdefault(r["family"], {"eligible": 0, "points": []})
            group["eligible"] += 1
            name = r["name"]
            if all(
                name in m and m[name]["shape"] == r["shape"] and "rms" in m[name]
                for m in maps
            ):
                group["points"].append(
                    {
                        "name": name,
                        "snr": r["snr"],
                        "rms": median(m[name]["rms"] for m in maps),
                        "selected": name in mask["names"],
                    }
                )
        for group in groups.values():
            pts = group["points"]
            group["rho"] = spearman([p["snr"] for p in pts], [p["rms"] for p in pts])
        return {"role": i, "captures": len(maps), "groups": groups}
    return None
