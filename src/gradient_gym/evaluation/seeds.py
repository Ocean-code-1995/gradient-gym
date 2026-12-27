"""Sampling seeds shared by inference, cache validation and paired replay."""

SEED_POLICY = "task-101-attempt-u32-v1"


def attempt_seed(seed: int, task_id: int, attempt: int) -> int:
    """Derive (seed + 101 * task_id + attempt) modulo 2**32.

    Attempt indices start at zero. Omitting the model role pairs sampling
    seeds across checkpoints; this is not an independent training replicate.
    """
    return (seed + task_id * 101 + attempt) % 2**32
