"""Run inside the isolated environment built by probe.py."""

import importlib
import sys
from importlib.util import find_spec
from pathlib import Path


def verify(mode: str, version: str) -> None:
    """Reject accidental checkout imports, missing extras and eager ML loading."""
    if version != f"{sys.version_info.major}.{sys.version_info.minor}":
        raise RuntimeError(f"Unexpected Python: {sys.version}")
    forbidden = ["pytest", "fastapi", "uvicorn", "mypy"]
    training = ["torch", "trl", "transformers", "datasets", "accelerate"]
    if mode == "core":
        forbidden.extend(training)
        expected = Path(sys.prefix).resolve()
        importlib.import_module("gradient_gym.cli.main")
    else:
        expected = Path("src").resolve()
        if any(find_spec(name) is None for name in training):
            raise RuntimeError("Missing worker training dependencies")
        importlib.import_module("gradient_gym.execution.worker")
    for name in forbidden:
        if find_spec(name) is not None:
            raise RuntimeError(f"Unexpected dependency: {name}")
    if set(training).intersection(sys.modules):
        raise RuntimeError("Import initialized the training stack")
    for name, module in tuple(sys.modules.items()):
        if name.split(".")[0] == "gradient_gym":
            paths = [module.__file__] if module.__file__ else list(module.__path__)
            if not paths or not all(
                Path(p).resolve().is_relative_to(expected) for p in paths
            ):
                raise RuntimeError(f"{name} outside {expected}: {paths}")
    print(f"Python {version}: {mode} imports verified", flush=True)


if __name__ == "__main__":
    verify(*sys.argv[1:])
