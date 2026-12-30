"""Human-readable exports use the same computed results as the dashboard."""

import json

from gradient_gym.artifacts.serialization import Row


def markdown(r: Row) -> str:
    """Explain available evidence, uncertainty and settings without inventing pairs."""
    lines = [
        "# Evaluation analysis · " + r["source"],
        "",
        f"Evaluation: {r['evaluation_id']} · {r['profile']} · version {r['version']}",
        f"Source manifest SHA-256: {r['source_sha256']}",
        f"Protocol SHA-256: {r['protocol_sha256']}",
        "",
        f"Mean fraction of tests passed: {r['base']:.2%} → {r['sft']:.2%} · gain {r['gain_pp']:+.2f} pp",
        f"{r['better']} improved / {r['tied']} tied / {r['worse']} regressed · {r['attempts']} attempts per task per model",
        f"**{r['verdict']}** · exploratory, conditional on the checkpoint pair. Not training-seed uncertainty.",
    ]
    if models := r.get("models"):
        lines.insert(
            2,
            f"Reference: {models['reference']} → Candidate: {models['candidate']}. Gain = candidate minus reference.",
        )
    lines.append(r["interpretation"])
    if r["win_rate"] is not None:
        lines.append(f"Win rate among changed tasks: {r['win_rate']:.2%}")
    if r["relative_pct"] is not None:
        lines.append(f"Relative change: {r['relative_pct']:+.2f}%")
    if r["interval_pp"]:
        a, b = r["interval_pp"]
        lines.append(
            f"{r['confidence']:.2%} paired bootstrap interval: [{a:+.2f}, {b:+.2f}] pp · {r['interval_source']}"
        )
    if r["practical"] is not None:
        lines.append(
            f"Lower bound exceeds retrospective threshold of {r['threshold']} pp: {r['practical']}"
        )
    for name, key in [
        ("Exact two-sided sign test (direction only, ties excluded)", "sign_p"),
        ("Paired permutation (exchangeable labels)", "permutation_p"),
    ]:
        if r[key] is not None:
            lines.append(f"{name}: p = {r[key]:.8g} (α = {r['alpha']})")
    if r["source"] == "aggregate":
        lines.extend(
            [
                "",
                "Original interval fixed. No individual tasks for resampling or permutation.",
                "",
                "## Agent behavior (descriptive)",
            ]
        )
        for arm, values in r["behavior"].items():
            if "tool_errors" not in values:
                lines.append(
                    f"- {arm}: reliability unavailable (missing or inconsistent counts)"
                )
            else:
                errors = int(values["tool_errors"])
                recovery = (
                    f"{int(values['recovered'])}/{errors} ({values['recovery_pct']:.2f}%)"
                    if errors
                    else "undefined (no errors)"
                )
                lines.append(
                    f"- {arm}: tool errors {errors}/{int(values['generations'])} ({values['tool_error_pct']:.2f}%); recovery {recovery}"
                )
            for k, v in values.items():
                if k in {
                    "tool_errors",
                    "generations",
                    "recovered",
                    "tool_error_pct",
                    "recovery_pct",
                }:
                    continue
                lines.append(f"- {arm} · {k}: {v:.4g}")
    if r["subsets"]:
        lines.extend(
            [
                "",
                "## Subset stability (central 95% of draws, not confidence intervals)",
                "",
            ]
        )
        for s in r["subsets"]:
            a, b = s["range_pp"]
            lines.append(
                f"- {s['size']} tasks: median {s['median_pp']:+.2f} pp [{a:+.2f}, {b:+.2f}] · {s['positive']:.1%} positive"
            )
    lines.extend(
        [
            "",
            "## Requested settings (unsupported methods skipped)",
            "",
            "```json",
            json.dumps(r["settings"], indent=2),
            "```",
            "",
        ]
    )
    return (
        "\n\n".join(line for line in lines[:-4] if line)
        + "\n\n"
        + "\n".join(lines[-4:])
    )
