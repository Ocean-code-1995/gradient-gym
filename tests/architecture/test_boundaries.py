"""Runtime dependency checks for the source tree, including deferred imports."""

import ast
import sys
from importlib.util import resolve_name
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[2] / "src"
JOBS = frozenset(
    """
    run_job inspect_job list_jobs cancel_job fetch_job_logs list_jobs_hardware
    get_credits create_bucket delete_bucket bucket_info batch_bucket_files
    download_bucket_files list_bucket_tree Volume JobStage
""".split()
)
HEAVY = {
    "torch",
    "trl",
    "transformers",
    "datasets",
    "huggingface_hub",
    "fastapi",
    "uvicorn",
}


class Dependencies(ast.NodeVisitor):
    """Trace explicit imports and reserved SDK operation names, not dynamic code."""

    def __init__(self, module: str) -> None:
        self.module = module
        self.package = module.rpartition(".")[0]
        self.layer = module.split(".")[1]
        self.errors: list[str] = []
        self.guards: set[str] = set()

    def visit_If(self, node: ast.If) -> None:
        if ast.unparse(node.test) in self.guards:
            for stmt in node.orelse:
                self.visit(stmt)
        else:
            self.generic_visit(node)

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            if alias.name == "typing":
                self.guards.add((alias.asname or "typing") + ".TYPE_CHECKING")
            self.check(node, alias.name)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        base = resolve_name("." * node.level + (node.module or ""), self.package)
        for alias in node.names:
            if base == "typing" and alias.name == "TYPE_CHECKING":
                self.guards.add(alias.asname or alias.name)
            self.check(node, base + "." + alias.name)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        if node.attr in JOBS:
            self.check(node, "huggingface_hub." + node.attr)
        self.generic_visit(node)

    def check(self, node: ast.stmt | ast.expr, target: str) -> None:
        root, _, rest = target.partition(".")
        area = rest.partition(".")[0] if root == "gradient_gym" else ""
        reason = ""
        if target == "gradient_gym.execution.hardware" or target.startswith(
            "gradient_gym.execution.hardware."
        ):
            reason = "use config.models.execution or execution.devices, capabilities or diagnostics"
        elif (
            self.module == "gradient_gym.execution.launch"
            and root not in sys.stdlib_module_names
        ):
            reason = "use only stdlib before worker installation"
        elif self.layer not in {"cli", "api"} and area in {"cli", "api"}:
            reason = "move shared operations into pipeline or domain modules"
        elif (
            area == "pipeline"
            and self.layer not in {"api", "cli", "pipeline"}
            and self.module != "gradient_gym.execution.worker"
        ):
            reason = "let pipeline coordinate domain operations"
        elif self.layer in {"config", "schemas"} and (
            root in HEAVY
            or area
            in {"training", "execution", "evaluation", "models", "data", "artifacts"}
        ):
            reason = "keep validation independent of runtime services"
        elif (
            root == "huggingface_hub"
            and target.split(".")[-1] in JOBS
            and not self.module.startswith(
                "gradient_gym.execution.providers.huggingface."
            )
        ):
            reason = "move Jobs operations into the Hugging Face provider adapter"
        if reason:
            self.errors.append(f"{self.module}:{node.lineno} -> {target}: {reason}")


def violations(module: str, source: str) -> list[str]:
    visitor = Dependencies(module)
    visitor.visit(ast.parse(source))
    return visitor.errors


def test_runtime_boundaries() -> None:
    errors = []
    for path in sorted((SRC / "gradient_gym").rglob("*.py")):
        module = ".".join(path.relative_to(SRC).with_suffix("").parts)
        errors.extend(violations(module, path.read_text(encoding="utf-8")))
    assert not errors, "\n" + "\n".join(errors)


@pytest.mark.parametrize(
    ("module", "source", "owner"),
    [
        (
            "training.sft",
            "def train():\n    from ..pipeline.preparation import verified",
            "pipeline",
        ),
        ("evaluation.metrics.scoring", "from ... import pipeline", "pipeline"),
        ("evaluation.evaluators.mbpp", "import gradient_gym.pipeline as p", "pipeline"),
        ("execution.devices", "from gradient_gym.pipeline import training", "pipeline"),
        ("artifacts.reader", "from gradient_gym import cli", "domain"),
        ("pipeline.worker", "import gradient_gym.api.app", "domain"),
        ("config.methods", "def build():\n    import torch", "validation"),
        ("schemas.traces", "from gradient_gym.training import registry", "validation"),
        ("pipeline.remote", "client.run_job()", "provider"),
        ("execution.worker", "from huggingface_hub import Volume", "provider"),
        (
            "pipeline.quotes",
            "from huggingface_hub import list_jobs as jobs",
            "provider",
        ),
        ("execution.launch", "import pydantic", "stdlib"),
        (
            "cli.doctor",
            "from gradient_gym.execution.hardware import probe",
            "diagnostics",
        ),
        ("execution.worker", "from . import hardware", "devices"),
        (
            "training.base",
            "import typing as t\nif t.TYPE_CHECKING:\n    pass\nelse:\n    from ..pipeline import worker",
            "pipeline",
        ),
    ],
)
def test_forbidden_edge(module: str, source: str, owner: str) -> None:
    errors = violations("gradient_gym." + module, source)
    assert len(errors) == 1
    assert module + ":" in errors[0] and " -> " in errors[0] and owner in errors[0]


@pytest.mark.parametrize(
    ("module", "source"),
    [
        (
            "training.base",
            "from typing import TYPE_CHECKING as types\nif types:\n    from ..pipeline import worker",
        ),
        (
            "training.base",
            "import typing\nif typing.TYPE_CHECKING:\n    from ..pipeline import worker",
        ),
        (
            "training.registry",
            "def create():\n    from .sft import SupervisedFineTuning",
        ),
        ("execution.worker", "from ..pipeline.training import run_training"),
        ("pipeline.training", "from gradient_gym.training import registry"),
        (
            "data.loaders.mbpp",
            "from huggingface_hub import HfApi\nHfApi().dataset_info(name)",
        ),
        ("execution.providers.huggingface.jobs", "api.inspect_job(job_id)"),
    ],
)
def test_allowed_edge(module: str, source: str) -> None:
    assert not violations("gradient_gym." + module, source)


def test_configuration_imports_are_lightweight() -> None:
    import subprocess

    subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            f"""
import importlib, pkgutil, sys
for root in ("gradient_gym.config","gradient_gym.schemas"):
    package=importlib.import_module(root)
    for module in pkgutil.walk_packages(package.__path__,root+"."):
        importlib.import_module(module.name)
loaded={HEAVY!r}.intersection(sys.modules)
assert not loaded, loaded
""",
        ],
        check=True,
        timeout=20,
    )
