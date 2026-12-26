"""Gradient Gym terminal adapter."""

import argparse
import sys
import time
import uuid
from pathlib import Path

from rich.console import Console
from rich.table import Table

from gradient_gym.artifacts.storage import Row, events, read, run_path
from gradient_gym.config.models.recipe import Recipe, load_recipe
from gradient_gym.evaluation.comparison.paired import replay
from gradient_gym.pipeline.experiment import submit
from gradient_gym.pipeline.history import TERMINAL, cancel, evaluation_path, history
from gradient_gym.pipeline.preparation import inspect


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
    print("Run:", path.name, flush=True)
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
                elif (path / "split-manifest.json").exists():
                    data = read(path / "split-manifest.json")
                    print({k: v for k, v in data.items() if k != "assignments"})
                return
        time.sleep(0.5)


def main() -> None:
    """Validate arguments and dispatch to the shared pipeline."""
    if sys.argv[1:2] == ["doctor"]:
        from .doctor import main as doctor

        doctor()
        return
    parser = argparse.ArgumentParser(prog="gradient-gym")
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("doctor")
    commands.add_parser("dashboard").add_argument("--port", type=int, default=8765)
    commands.add_parser("list")
    commands.add_parser("cancel").add_argument("id")
    commands.add_parser("status").add_argument("id")
    commands.add_parser("report").add_argument("--evaluation", required=True)
    commands.add_parser("resume").add_argument("--run", required=True)
    ev = commands.add_parser("evaluate")
    ev.add_argument("--run", required=True)
    ev.add_argument("--compare-base", action="store_true")
    ev.add_argument("--fresh", action="store_true")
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
    args = parser.parse_args()
    try:
        if args.action == "dashboard":
            import uvicorn

            from gradient_gym.api.app import build

            uvicorn.run(build(args.port), host="127.0.0.1", port=args.port)
        elif args.action == "list":
            Console().print(history())
        elif args.action == "cancel":
            cancel(run_path(args.id))
        elif args.action == "status":
            Console().print(events(run_path(args.id))[-1])
        elif args.action == "report":
            render_report(replay(evaluation_path(run_path(args.evaluation))))
        elif args.action in ("evaluate", "resume"):
            req = read(run_path(args.run) / "request.json")
            wait(
                submit(
                    Recipe.model_validate(req["recipe"]),
                    req["profile"],
                    "resume"
                    if args.action == "resume"
                    else "fresh"
                    if args.fresh
                    else "evaluate",
                    uuid.uuid4().hex,
                    args.run,
                )
            )
        else:
            recipe = load_recipe(args.recipe)
            if args.action == "inspect-data":
                for item in history():
                    path = run_path(item["id"])
                    if (
                        item["prepared"]
                        and item["profile"] == args.profile
                        and read(path / "request.json")["recipe"] == recipe.model_dump()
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
                wait(submit(recipe, args.profile, args.action, uuid.uuid4().hex))
    except Exception as exc:
        parser.error(str(exc))
