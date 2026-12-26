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
    try:
        if sys.argv[3] == "training":
            from gradient_gym.pipeline.training import run_training

            run_training(path, read(path / "request.json")["profile"] == "quick")
        else:
            from gradient_gym.evaluation.harness import evaluate

            evaluate(source, evaluation_dir(source, identity(path)), sys.argv[3], path)
    except Exception as exc:
        from gradient_gym.artifacts.storage import redact

        save(path / "stage-error.json", redact(str(exc)))
        raise


if __name__ == "__main__":
    main()
