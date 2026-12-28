import pytest

from gradient_gym.pipeline.course_progress import parse_progress


@pytest.mark.parametrize(
    "line",
    [
        "[eval] /models/base: 772/771, running mean 0.5",
        "[eval] /models/sft: 2/771, running mean 1.1",
        "[eval] /models/x: 2/771, running mean 0.1",
        "[eval] /models/sft: 2/771, running mean NaN",
        "[eval] /models/sft: 2/771, running mean 0.5 secret",
        "[compare] summary",
    ],
)
def test_ignore_unknown(line: str) -> None:
    assert parse_progress(line) is None


def test_arm_result() -> None:
    point = parse_progress(
        "[eval] RESULT /models/base: mean fraction of hidden tests passed = 0.4851"
    )
    assert point and point.kind == "arm_result" and point.done == 771
