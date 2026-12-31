"""Private worker entry point; one fresh process per GPU stage."""

import sys

from gradient_gym.artifacts.layout import (
    evaluation_dir,
    identity,
)
from gradient_gym.artifacts.storage import read, run_path, save
from gradient_gym.config.profiles import EffectiveProfile
from gradient_gym.pipeline.lifecycle import execute


def main() -> None:
    """Dispatch only known stages of a persisted request."""
    path = run_path(sys.argv[1])
    if len(sys.argv) == 2:
        if (path / "benchmark.json").exists() or (
            (path / "remote.json").exists()
            and read(path / "remote.json").get("scoring")
        ):
            from .benchmark_run import execute_benchmark

            execute_benchmark(path)
            return
        execute(path)
        return
    source = run_path(sys.argv[2])
    try:
        stage = sys.argv[3]
        if stage == "training":
            from gradient_gym.pipeline.training import run_training

            run_training(
                path,
                EffectiveProfile.model_validate(
                    read(path / "request.json")["effective"]
                ),
            )
        elif stage in ("base", "sft"):
            from gradient_gym.pipeline.evaluation import run_evaluation

            run_evaluation(
                source,
                evaluation_dir(source, identity(path)),
                "base" if stage == "base" else "sft",
                path,
            )
        else:
            raise ValueError("Unknown worker stage")
    except Exception as exc:
        from gradient_gym.artifacts.storage import redact

        save(path / "stage-error.json", redact(str(exc)))
        raise


if __name__ == "__main__":
    main()
