"""Local diagnostics and offline remote plan validation."""

import argparse
from pathlib import Path

import yaml

from gradient_gym.config.models.execution import Execution
from gradient_gym.execution.diagnostics import probe


def main() -> None:
    """Check local hardware or validate remote settings without submitting work."""
    parser = argparse.ArgumentParser(prog="gradient-gym")
    doctor = parser.add_subparsers(required=True).add_parser("doctor")
    doctor.add_argument("recipe", nargs="?", type=Path)
    doctor.add_argument("--remote", action="store_true")
    doctor.add_argument("--device", choices=["auto", "cuda", "mps", "cpu"])
    args = parser.parse_args()
    try:
        data = yaml.safe_load(args.recipe.read_text()) if args.recipe else {}
        if not isinstance(data, dict) or not isinstance(
            data.get("execution", {}), dict
        ):
            raise ValueError("Expected a YAML mapping with an execution section")
        options = data.get("execution", {}).copy()
        if args.remote:
            options["provider"] = "huggingface"
        if args.device:
            options["device"] = args.device
        config = Execution(**options)
        print(f"Execution provider    {config.provider}")
        print(
            f"Requested device      {config.device} · require_gpu={config.require_gpu}"
        )
        if config.provider == "huggingface":
            print("Plan only             Worker hardware unverified. No job submitted.")
            return
        for label, value in probe(config).items():
            print(f"{label:21} {value}")
    except ImportError as exc:
        parser.error(f"{exc}. Install the GPU dependencies with uv sync --extra gpu")
    except (ValueError, OSError, RuntimeError, yaml.YAMLError) as exc:
        parser.error(str(exc))
