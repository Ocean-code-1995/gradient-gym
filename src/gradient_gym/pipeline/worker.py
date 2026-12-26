"""Private worker entry point; one fresh process per GPU stage."""

import sys

from gradient_gym.artifacts.layout import (
    evaluation_dir,
    identity,
)
from gradient_gym.artifacts.storage import read, run_path, save
from gradient_gym.pipeline.experiment import execute


def main() -> None:
    """Dispatch only known stages of a persisted request."""
    path = run_path(sys.argv[1])
    if len(sys.argv) == 2:
        execute(path)
        return
    source = run_path(sys.argv[2])
    folder = evaluation_dir(run_path(sys.argv[3]), identity(path))
    try:
        if sys.argv[4] == "training":
            from gradient_gym.training.sft import train

            train(path, read(path / "request.json")["profile"] == "quick")
        else:
            from gradient_gym.evaluation.harness import evaluate

            evaluate(source, folder, sys.argv[4], path)
    except Exception as exc:
        from gradient_gym.artifacts.storage import redact

        save(path / "stage-error.json", redact(str(exc)))
        raise


if __name__ == "__main__":
    main()
