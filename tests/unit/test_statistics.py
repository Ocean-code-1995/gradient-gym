from pathlib import Path

import pytest
import yaml

from gradient_gym.analysis.engine import calculate, interpret_interval, sign_p
from gradient_gym.analysis.evidence import Evidence, Task, course_evidence
from gradient_gym.analysis.settings import AnalysisConfig, Statistics, Subsampling
from gradient_gym.execution.launch import COURSE_COMMAND_V1


def test_summary() -> None:
    protocol = {
        "command": COURSE_COMMAND_V1,
        "tasks": 257,
        "attempts": 3,
        "scoring_policy": "mbpp-all-tests-including-example-v1",
    }
    logs = [
        "[eval] RESULT /models/base: mean fraction of hidden tests passed = 0.4851",
        "[eval] RESULT /models/sft: mean fraction of hidden tests passed = 0.5848",
        "[compare] /models/sft - /models/base: +0.0998 [+0.0610, +0.1382], share of draws above 0 1.000, problems better/worse/tied 94/47/116",
        "[eval] /models/base: 366/771 runs hit a tool error, 111 of them still passed every test (30.3%)",
    ]
    cfg = AnalysisConfig.model_validate(
        yaml.safe_load(Path("configs/statistics.yaml").read_text())
    )
    r = calculate(course_evidence(logs, protocol), cfg.statistics)
    assert r["gain_pp"] == 9.98 and r["interval_pp"] == pytest.approx([6.10, 13.82])
    assert r["sign_p"] == pytest.approx(0.0000933448974)
    assert r["behavior"]["base"]["tool_error_pct"] == pytest.approx(100 * 366 / 771)
    assert r["behavior"]["base"]["recovery_pct"] == pytest.approx(100 * 111 / 366)
    for count, recovered in [(0, 0), (1, 0), (3, 4), (800, 1)]:
        line = f"[eval] /models/base: {count}/771 runs hit a tool error, {recovered} of them still passed every test"
        arm = course_evidence([*logs[:-1], line], protocol).behavior["base"]
        assert ("tool_errors" in arm) == (recovered <= count <= 771)
        assert arm.get("recovery_pct") == (0 if count == 1 else None)
    assert (
        "tool_errors"
        not in course_evidence([*logs, logs[-1]], protocol).behavior["base"]
    )
    assert not r["histogram"] and not r["subsets"] and r["permutation_p"] is None
    with pytest.raises(ValueError):
        course_evidence(logs[:2], protocol)
    with pytest.raises(ValueError):
        course_evidence(logs + logs, protocol)


@pytest.mark.parametrize("score", [0.0, 1.0])
def test_repeatable_task_analysis(score: float) -> None:
    data = Evidence(
        source="task-level",
        profile="development",
        attempts=3,
        base=0.0,
        sft=score,
        gain_pp=100 * score,
        better=int(score * 10),
        worse=0,
        tied=int(10 - score * 10),
        tasks=[Task(task_id=i, base=0.0, sft=score, gain=score) for i in range(10)],
    )
    cfg = Statistics()
    r = calculate(data, cfg)
    assert r == calculate(data, cfg) and r["relative_pct"] is None
    assert r["interval_pp"] == [100 * score] * 2
    assert [s["size"] for s in r["subsets"]] == [2, 4, 6, 8]
    assert all(s["positive"] == score for s in r["subsets"])
    assert sum(b["count"] for b in r["histogram"]) == 5000
    if score:
        assert 0 < r["permutation_p"] < 0.01
    else:
        assert r["permutation_p"] == 1 and r["sign_p"] is None
    assert sign_p(1, 1) == 1 and sign_p(3, 0) == 0.25


def test_invalid_settings() -> None:
    with pytest.raises(ValueError):
        Subsampling(fractions=[0.5, 0.5])
    with pytest.raises(ValueError):
        Statistics(significance_level=float("nan"))
    with pytest.raises(ValueError):
        AnalysisConfig.model_validate({"statistics": {"extra": True}})


@pytest.mark.parametrize(
    ("bounds", "phrase"),
    [
        ([-1.0, 0.0], "Inconclusive"),
        ([-3.0, -1.0], "Regression"),
        ([1.0, 2.0], "at or below"),
        ([2.0, 3.0], "uncertain"),
        ([3.0, 4.0], "exceeds"),
        ([1.0, 1.0], "Zero-width"),
    ],
)
def test_threshold(bounds: list[float], phrase: str) -> None:
    assert phrase in interpret_interval(bounds, 2, False)
    assert interpret_interval(bounds, 0, True) == "Diagnostic only"
