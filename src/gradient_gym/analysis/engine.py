"""Task-level uncertainty for a fixed checkpoint pair, not training seed variability."""

from math import comb, fsum
from random import Random
from statistics import fmean, median

from gradient_gym.artifacts.serialization import Row

from .evidence import Evidence
from .settings import Statistics


def sign_p(wins: int, losses: int) -> float | None:
    """Return the exact two-sided binomial tail conditional on non-tied tasks."""
    n = wins + losses
    if n == 0:
        return None
    return min(
        1.0, 2 * sum(comb(n, i) for i in range(min(wins, losses) + 1)) / (1 << n)
    )


def _bounds(values: list[float], level: float) -> list[float]:
    ordered = sorted(values)
    trim = int(len(ordered) * (1 - level) / 2 + 1e-10)
    return [ordered[trim], ordered[-1 - trim]]


def _histogram(
    values: list[float], domain: tuple[float, float] | None = None
) -> list[Row]:
    low, high = domain or (min(values), max(values))
    width = (high - low) / 20
    bins = [0] * (20 if width else 1)
    for x in values:
        bins[min(19, int((x - low) / width)) if width else 0] += 1
    return [
        {"low": low + i * width, "high": low + (i + 1) * width, "count": count}
        for i, count in enumerate(bins)
    ]


def _permutation(d: list[float], count: int, seed: int) -> float:
    rng = Random(seed)
    observed = abs(fsum(d))
    extreme = sum(
        abs(fsum(x if rng.getrandbits(1) else -x for x in d)) >= observed - 1e-12
        for _ in range(count)
    )
    return (1 + extreme) / (count + 1)


def _stability(d: list[float], cfg: Statistics) -> list[Row]:
    sizes = sorted({max(1, round(f * len(d))) for f in cfg.subsampling.fractions})
    rows = []
    for size in sizes:
        if size >= len(d):
            continue
        rng = Random(f"{cfg.seed}:{size}")
        gains = [fmean(rng.sample(d, size)) for _ in range(cfg.subsampling.n_resamples)]
        rows.append(
            {
                "size": size,
                "median_pp": median(gains),
                "range_pp": _bounds(gains, 0.95),
                "positive": sum(x > 0 for x in gains) / len(gains),
            }
        )
    return rows


def interpret_interval(
    interval: list[float] | None, threshold: float, diagnostic: bool
) -> str:
    """Describe the paired gain in pp without inferring equivalence or seed stability."""
    if diagnostic:
        return "Diagnostic only"
    if not interval:
        return "Interval unavailable"
    lo, hi = interval
    if hi < 0:
        decision = "Regression: the interval favors the reference model."
    elif lo <= 0:
        decision = "Inconclusive: the interval includes zero. This does not establish equivalence."
    elif lo > threshold:
        decision = "Positive gain: the entire interval exceeds the exploratory target."
    elif hi <= threshold:
        decision = "Positive gain: the interval is at or below the exploratory target."
    else:
        decision = "Positive gain: exceeding the exploratory target is uncertain."
    return decision + (
        " Zero-width interval; check task variation." if lo == hi else ""
    )


def calculate(data: Evidence, cfg: Statistics) -> Row:
    """Estimate changes in percentage points. Never simulate missing course pairs."""
    paired = bool(data.tasks)
    interval = data.interval_pp if not paired else None
    level = 0.95 if not paired else cfg.bootstrap.confidence_level
    arms: list[Row] = []
    histogram = []
    stability = []
    permutation = None
    if paired:
        d = [100 * t.gain for t in sorted(data.tasks, key=lambda t: t.task_id)]
        if cfg.bootstrap.enabled:
            rng = Random(cfg.seed)
            tasks = sorted(data.tasks, key=lambda t: t.task_id)
            means = []
            reference: list[float] = []
            candidate: list[float] = []
            for _ in range(cfg.bootstrap.n_resamples):
                sample = rng.choices(tasks, k=len(tasks))
                means.append(fmean(100 * t.gain for t in sample))
                reference.append(fmean(t.base for t in sample))
                candidate.append(fmean(t.sft for t in sample))
            domain = (min(reference + candidate), max(reference + candidate))
            arms = [
                {"interval": _bounds(values, level), "bins": _histogram(values, domain)}
                for values in (reference, candidate)
            ]
            interval = _bounds(means, level)
            histogram = _histogram(means)
        if cfg.permutation_test.enabled:
            permutation = _permutation(d, cfg.permutation_test.n_permutations, cfg.seed)
        if cfg.subsampling.enabled:
            stability = _stability(d, cfg)
    wins, losses = data.better, data.worse
    direction = sign_p(wins, losses) if cfg.sign_test.enabled else None
    verdict = "Interval unavailable"
    practical = None
    diagnostic = data.profile in ("smoke", "quick")
    if interval:
        lo, hi = interval
        verdict = (
            "Improvement" if lo > 0 else "Regression" if hi < 0 else "Inconclusive"
        )
        practical = lo > cfg.minimum_effect_pp
    return {
        **data.model_dump(),
        "interval_pp": interval,
        "confidence": level if interval else None,
        "relative_pct": data.gain_pp / data.base if data.base else None,
        "sign_p": direction,
        "permutation_p": permutation,
        "win_rate": wins / (wins + losses) if wins + losses else None,
        "ratio": wins / losses if losses else None,
        "verdict": "Diagnostic only" if diagnostic else verdict,
        "practical": None if diagnostic else practical,
        "histogram": histogram,
        "arms": arms,
        "subsets": stability,
        "interpretation": interpret_interval(
            interval, cfg.minimum_effect_pp, diagnostic
        ),
        "alpha": cfg.significance_level,
        "threshold": cfg.minimum_effect_pp,
    }
