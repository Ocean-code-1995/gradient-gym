"""Local MBPP scoring: the first example is also a scored test."""

from dataclasses import dataclass

from gradient_gym.artifacts.storage import Row

SCORING_POLICY = "mbpp-all-tests-including-example-v1"


@dataclass(frozen=True)
class TaskTests:
    """The prompt example and ordered tests used for both scoring and counts."""

    example: str
    scored: tuple[str, ...]


def select_tests(problem: Row) -> TaskTests:
    """Select the first test for the prompt and all tests for scoring.

    Raises:
        ValueError: If the list is empty or a test is not a nonblank string.
    """
    tests = problem.get("test_list")
    if (
        not isinstance(tests, list)
        or not tests
        or not all(isinstance(test, str) and test.strip() for test in tests)
    ):
        raise ValueError(f"Task {problem['task_id']}: expected non-empty MBPP tests")
    return TaskTests(tests[0], tuple(tests))
