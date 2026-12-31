"""Gradient Gym terminal adapter."""

import argparse
import sys
import time
import uuid
from pathlib import Path

from rich.console import Console
from rich.table import Table

from gradient_gym.artifacts.layout import (
    component,
    file,
    identity,
    locate,
)
from gradient_gym.artifacts.storage import Row, events, read
from gradient_gym.config.models.recipe import Recipe, load_recipe
from gradient_gym.evaluation.comparison.paired import replay
from gradient_gym.pipeline.history import TERMINAL, cancel, evaluation_path, history
from gradient_gym.pipeline.preparation import inspect
from gradient_gym.pipeline.submission import submit


def render_report(result: Row) -> None:
    """Render the same task-level effect as the browser."""
    console = Console()
    console.print(result["scope"], result["verdict"])
    console.print(
        f"Base {result['base']:.2%} → SFT {result['sft']:.2%} · Δ {result['gain_pp']:+.2f} pp · 95% CI {result['interval_pp']}"
    )
    console.print({k: result[k] for k in ("better", "worse", "tied")})


def wait(path: Path) -> None:
    """Follow durable history until the worker reports completion."""
    print("Run:", identity(path), flush=True)
    cursor = 0
    while True:
        for row in events(path, cursor):
            cursor = row["id"]
            print(
                row["stage"],
                {
                    k: v
                    for k, v in row.items()
                    if k not in ("version", "time", "stage", "id", "run_id")
                },
                flush=True,
            )
            if row.get("status") in TERMINAL:
                if row["status"] != "succeeded":
                    raise RuntimeError(row.get("error", "Cancelled"))
                if "evaluation" in row:
                    render_report(replay(evaluation_path(path)))
                elif (file(path, "split-manifest.json")).exists():
                    data = read(file(path, "split-manifest.json"))
                    print({k: v for k, v in data.items() if k != "assignments"})
                return
        time.sleep(0.5)


def main() -> None:
    """Dispatch local commands and delegate jobs and doctor to their own parsers.

    Local workflow errors become terminal usage errors. A returned request ID
    identifies a run; completion is reported separately through its events.
    """
    if sys.argv[1:2] == ["jobs"]:
        from .jobs import main as jobs

        del sys.argv[1]
        jobs()
        return
    if sys.argv[1:2] == ["doctor"]:
        from .doctor import main as doctor

        doctor()
        return
    parser = argparse.ArgumentParser(prog="gradient-gym")
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("jobs", help="Review and control HF Jobs")
    commands.add_parser("doctor")
    study = commands.add_parser("study", help="Prepare offline Quick recipes only")
    study.add_argument("design", type=Path)
    study.add_argument("destination", type=Path)
    study.add_argument(
        "--template", type=Path, default=Path("configs/experiments/mbpp-sft.yaml")
    )
    models = commands.add_parser("models")
    models.add_argument("operation", nargs="?", default="list")
    models.add_argument("name", nargs="?", default="")
    models.add_argument("--revision", default="main")
    models.add_argument("--confirmation", default="")
    select = commands.add_parser("select")
    select.add_argument("policy", type=Path)
    select.add_argument("--save", action="store_true")
    commands.add_parser("lora-preview").add_argument("recipe", type=Path)
    scan = commands.add_parser("spectrum")
    scan.add_argument("--revision")
    scan.add_argument("--model", default="Qwen/Qwen3-1.7B")
    scan.add_argument("--device", default="cpu")
    scan.add_argument("--open")
    commands.add_parser("dashboard").add_argument("--port", type=int, default=8765)
    listing = commands.add_parser("list")
    for flag in ("created-after", "created-before", "method", "status", "experiment"):
        listing.add_argument("--" + flag)
    analysis = commands.add_parser(
        "analyze", help="Analyze a saved evaluation without inference"
    )
    analysis.add_argument("id")
    analysis.add_argument("--config", type=Path)
    analysis.add_argument("--save", action="store_true")
    comparison = commands.add_parser("compare")
    comparison.add_argument("ids", nargs="+")
    comparison.add_argument("--draws", type=int, default=5000, choices=[5000, 10000])
    commands.add_parser("cancel").add_argument("id")
    commands.add_parser("status").add_argument("id")
    commands.add_parser("report").add_argument("--evaluation", required=True)
    commands.add_parser("resume").add_argument("--run", required=True)
    ev = commands.add_parser("evaluate")
    ev.add_argument("--run", required=True)
    ev.add_argument(
        "--compare-base",
        action="store_true",
        help="Compare against the base (default; reuse compatible scores)",
    )
    ev.add_argument(
        "--fresh",
        action="store_true",
        help="Force new baseline inference even with --compare-base",
    )
    for name in ("run", "baseline", "validate", "prepare", "inspect-data"):
        sub = commands.add_parser(name)
        sub.add_argument("recipe", type=Path)
        sub.add_argument(
            "--profile",
            choices=["quick", "development"] + (["smoke"] if name == "run" else []),
            default="development",
        )
        if name == "inspect-data":
            sub.add_argument("--sample", type=int, default=10)
    from gradient_gym.artifacts import ExperimentReader
    from gradient_gym.artifacts.layout import ROOT

    commands.add_parser("recover").add_argument("id")
    commands.add_parser("verify").add_argument("id")
    for command in commands.choices.values():
        command.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    root = (args.output_dir or ROOT).expanduser().resolve()

    def resolve(key: str) -> Path:
        """Resolve a run ID only in the selected output root."""
        return locate(key, root)

    try:
        if args.action == "lora-preview":
            from gradient_gym.model_analysis.spectrum import Scan
            from gradient_gym.pipeline.lora_preview import preview as adapters

            cfg = load_recipe(args.recipe)
            if cfg.training.selection.strategy != "lora":
                raise ValueError("Set training.selection.strategy to lora")
            Console().print_json(
                data=adapters(
                    root,
                    Scan(model=cfg.model.name, revision=cfg.model.revision),
                    cfg.training.selection,
                )
            )
            return
        if args.action == "study":
            import yaml

            from gradient_gym.pipeline.study import Study, materialize

            design = Study.model_validate(yaml.safe_load(args.design.read_text()))
            Console().print_json(
                data=materialize(root, args.template, design, args.destination)
            )
            return
        if args.action == "models":
            from gradient_gym.models.library import (
                Request,
                operate,
            )
            from gradient_gym.models.library import listing as list_models

            Console().print_json(
                data=list_models(root)
                if args.operation == "list"
                else operate(
                    root,
                    Request(
                        name=args.name,
                        revision=args.revision,
                        action=args.operation,
                        confirmation=args.confirmation,
                    ),
                )
            )
            return
        if args.action == "select":
            import yaml

            from gradient_gym.selection.policies import Policy
            from gradient_gym.selection.policies import resolve as resolve_selection

            Console().print_json(
                data=resolve_selection(
                    root,
                    Policy.model_validate(yaml.safe_load(args.policy.read_text())),
                    args.save,
                )
            )
            return
        if args.action == "spectrum":
            from gradient_gym.model_analysis.spectrum import Scan, reopen
            from gradient_gym.model_analysis.spectrum import analyze as scan_model

            result = (
                reopen(root, args.open)
                if args.open
                else scan_model(
                    root,
                    Scan(model=args.model, revision=args.revision, device=args.device),
                    lambda i, n: print(f"Matrix {i + 1}/{n}", file=sys.stderr),
                )
            )
            Console().print_json(data=result)
            return
        if args.action == "analyze":
            import yaml

            from gradient_gym.analysis.settings import AnalysisConfig
            from gradient_gym.pipeline.statistics import statistics_report

            options = (
                AnalysisConfig.model_validate(
                    yaml.safe_load(args.config.read_text())
                ).statistics
                if args.config
                else None
            )
            analysis_result = statistics_report(
                resolve(args.id), options, persist=args.save
            )
            print(analysis_result["markdown"])
            if args.save:
                print("Saved:", analysis_result["path"])
        elif args.action == "recover":
            from gradient_gym.artifacts.writer import recover

            print(recover(resolve(args.id)))
        elif args.action == "verify":
            errors = ExperimentReader(root).verify(args.id)
            if errors:
                raise ValueError(f"Damaged artifacts: {errors}")
            print("Integrity verified")
        elif args.action == "dashboard":
            import uvicorn

            from gradient_gym.api.app import build

            uvicorn.run(
                build(args.port, args.output_dir), host="127.0.0.1", port=args.port
            )
        elif args.action == "list":
            records = ExperimentReader(root).list_runs(
                args.experiment,
                args.method,
                args.status,
                args.created_after,
                args.created_before,
            )
            Console().print(
                [
                    {
                        k: r.get(k)
                        for k in (
                            "run_id",
                            "experiment",
                            "run_name",
                            "created_at",
                            "status",
                        )
                    }
                    for r in records
                ]
            )
        elif args.action == "compare":
            from gradient_gym.pipeline.analysis import analyze

            result = analyze(root, args.ids, args.draws)
            print(result["report"], result["path"])
        elif args.action == "cancel":
            cancel(resolve(args.id))
        elif args.action == "status":
            Console().print(events(resolve(args.id))[-1])
        elif args.action == "report":
            folder = evaluation_path(resolve(args.evaluation))
            if (folder / "course.json").exists():
                print((folder / "report.md").read_text())
            else:
                render_report(replay(folder))
        elif args.action in ("evaluate", "resume"):
            req = read(component(resolve(args.run), "request.json"))
            recipe = Recipe.model_validate(req["recipe"])
            wait(
                submit(
                    recipe,
                    req["profile"],
                    "resume"
                    if args.action == "resume"
                    else "fresh"
                    if args.fresh
                    else "evaluate",
                    uuid.uuid4().hex,
                    args.run,
                    root_override=root,
                )
            )
        else:
            recipe = load_recipe(args.recipe)
            root = (
                (args.output_dir or Path(recipe.artifacts.output_dir or ROOT))
                .expanduser()
                .resolve()
            )
            if args.output_dir:
                recipe.artifacts.output_dir = str(root)
            if args.action == "inspect-data":
                recipe.artifacts.output_dir = None
                for item in history(root):
                    path = resolve(item["id"])
                    if (
                        item["prepared"]
                        and item["profile"] == args.profile
                        and Recipe.model_validate(read(path / "request.json")["recipe"])
                        == recipe
                    ):
                        break
                else:
                    raise ValueError("Prepare this recipe first")
                for row in inspect(path, args.sample):
                    table = Table(
                        "Token",
                        "ID",
                        "Label",
                        title=f"Task {row['task_id']} · {row['partition']} · {row['fraction']:.1%} supervised",
                    )
                    for token, i, label in zip(
                        row["tokens"], row["input_ids"], row["labels"], strict=True
                    ):
                        table.add_row(repr(token), str(i), str(label))
                    Console(markup=False).print(table)
            else:
                from gradient_gym.config.profiles import resolve_profile

                if args.action == "run":
                    schedule = resolve_profile(recipe, args.profile)
                    if schedule.advisory:
                        Console(stderr=True).print(schedule.advisory.model_dump())
                    if schedule.baseline:
                        Console(stderr=True).print(
                            "One extra validation pass before training."
                        )
                wait(submit(recipe, args.profile, args.action, uuid.uuid4().hex))
    except Exception as exc:
        parser.error(str(exc))
