"""Sampling seeds shared by inference, cache validation and paired replay."""

SEED_POLICY = "task-101-attempt-u32-v1"


def attempt_seed(seed: int, task_id: int, attempt: int) -> int:
    """Return the original unsigned 32-bit seed for a zero-based attempt."""
    return (seed + task_id * 101 + attempt) % 2**32
