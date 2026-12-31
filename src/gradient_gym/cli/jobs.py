"""Explicit review and one-attempt paid confirmation in the terminal."""

import argparse
import time
from pathlib import Path

from pydantic import ValidationError
from rich.console import Console

from gradient_gym.artifacts.layout import ROOT, locate
from gradient_gym.artifacts.manifest import load_manifest
from gradient_gym.artifacts.storage import events, read
from gradient_gym.config.models.recipe import Recipe, load_recipe
from gradient_gym.execution.providers.huggingface import client, readiness
from gradient_gym.execution.providers.huggingface.hub import Hub
from gradient_gym.pipeline.provisioning import Provisioning
from gradient_gym.pipeline.quotes import Request, review
from gradient_gym.pipeline.remote import submit_remote, sync
from gradient_gym.pipeline.remote_results import download


def main() -> None:
    """Review, approve or monitor a single remote stage from the terminal.

    Review does not reserve a machine. Start requires explicit confirmation
    of the displayed stage and quote. Sync reconciles once; watch repeats
    until the local record closes. Inspect uncertain submissions before retrying.
    """
    parser = argparse.ArgumentParser(prog="gradient-gym jobs")
    parser.add_argument(
        "operation",
        choices=[
            "diagnostics",
            "scoring",
            "credentials",
            "create-repo",
            "catalog",
            "review",
            "start",
            "sync",
            "watch",
            "download",
            "cancel",
        ],
    )
    parser.add_argument(
        "target",
        nargs="?",
        help="Recipe for training/probe; run ID for evaluation or monitoring",
    )
    parser.add_argument(
        "--stage", choices=["probe", "training", "evaluation"], default="training"
    )
    parser.add_argument("--profile", choices=["quick", "development"], default="quick")
    parser.add_argument("--output-dir", type=Path, default=ROOT)
    parser.add_argument("--hardware")
    parser.add_argument("--timeout")
    parser.add_argument(
        "--action",
        choices=["status", "check", "restore", "retry", "discard"],
        default="status",
    )
    parser.add_argument("--reference", help="Standard MBPP reference model or run")
    parser.add_argument(
        "--keep-previews",
        action="store_true",
        help="Keep private answer excerpts locally for 24 hours",
    )
    args = parser.parse_args()
    if args.keep_previews and not args.reference:
        parser.error("Previews require a Standard --reference")
    if args.reference and (
        args.stage != "evaluation" or args.operation not in ("review", "start")
    ):
        parser.error("--reference is for evaluation review/start only")
    root = args.output_dir.expanduser().resolve()
    out = Console(markup=False)
    try:
        if args.operation == "diagnostics" and args.target:
            from gradient_gym.pipeline.failure_analysis import breakdown

            out.print_json(data=breakdown(locate(args.target, root)))
            return
        if args.operation == "credentials":
            out.print(readiness(True))
            return
        if args.operation == "scoring" and args.target:
            from gradient_gym.pipeline.scoring_recovery import recover_scoring

            if (
                args.action == "discard"
                and input("Type DISCARD to remove cached answers: ") != "DISCARD"
            ):
                parser.error("Cancelled")
            out.print(
                recover_scoring(
                    locate(args.target, root),
                    args.action,
                    client() if args.action == "restore" else None,
                )
            )
            return
        api = client()
        if args.operation == "create-repo":
            if not args.target or not isinstance(api.repository, Hub):
                parser.error("Provide a personal model name without owner")
            approvals = Provisioning()
            proposal = approvals.review(api.repository, str(root), args.target)
            repo = proposal["repo"]
            out.print(
                "Private Hub model only; no job. Future training workers receive this writer including any creation rights."
            )
            phrase = "CREATE " + repo
            if input(f"Type {phrase} to confirm: ") != phrase:
                parser.error("Cancelled")
            outcome = approvals.confirm(
                api.repository, str(root), repo, proposal["ticket"]
            )
            out.print(outcome)
            if outcome["state"] != "ready":
                parser.error(
                    "Check the exact repository and access before proceeding. Do not retry blindly."
                )
            return
        if args.operation == "catalog":
            out.print(api.discovery.catalog().model_dump())
            return
        if not args.target:
            parser.error("Provide a recipe or run ID")
        if args.operation in ("review", "start"):
            source = None
            if args.stage == "evaluation":
                source = args.target
                saved = read(locate(source, root) / "request.json")
                cfg = Recipe.model_validate(saved["recipe"])
                args.profile = saved["profile"]
            else:
                cfg = load_recipe(Path(args.target))
            if args.hardware or args.timeout:
                raw = cfg.model_dump()
                stage = raw["execution"]["evaluation" if source else "training"]
                if not stage:
                    raise ValueError(
                        "Configure hardware for this stage before overriding it"
                    )
                if args.hardware:
                    stage["hardware"] = args.hardware
                if args.timeout:
                    stage["timeout"] = args.timeout
                cfg = Recipe.model_validate(raw)
            from gradient_gym.pipeline.benchmark_models import Pair

            req = Request(
                benchmark=Pair(
                    reference=args.reference,
                    seed=42,
                    temperature=0.8,
                    candidate=args.target,
                    previews=args.keep_previews,
                )
                if args.reference
                else None,
                recipe=cfg,
                profile=args.profile,
                stage=args.stage,
                source=source,
            )
            plan, _ = review(api, root, req)
            out.print(plan)
            if (
                req.stage == "training"
                and plan["effective"].get("version") == 2
                and plan["effective"]["attempts"]
            ):
                out.print("One extra validation pass before training.")
            out.print(
                "One attempt only. Estimate is illustrative. Timeout exposure is not a billing cap. Startup, minute rounding and private storage may add cost."
            )
            if args.operation == "start":
                phrase = "PAY " + req.stage + " " + plan["approval"][:10]
                if input(f"Type {phrase} to confirm: ") != phrase:
                    parser.error("No submission")
                out.print("Run:", submit_remote(api, root, req, plan["approval"]))
            return
        path = locate(args.target, root)
        if args.operation == "download":
            out.print(download(api, path))
            return
        cursor = 0
        while True:
            info = sync(api, path, cancel=args.operation == "cancel")
            out.print(
                {
                    k: info.get(k)
                    for k in (
                        "job_id",
                        "state",
                        "cancel_pending",
                        "released",
                        "bucket",
                        "cleanup",
                        "revision",
                        "comparison",
                    )
                }
            )
            import sqlite3

            from gradient_gym.artifacts.telemetry import resources

            try:
                snapshot = resources(path, 5)
                if snapshot["samples"]:
                    out.print(snapshot["summary"] or snapshot["samples"][-1])
            except (OSError, ValueError, sqlite3.Error):
                out.print("Hardware metrics unavailable")
            for row in events(path, cursor):
                out.print(row)
                cursor = row["id"]
            if load_manifest(path).status in {"failed", "cancelled"}:
                parser.error("Job did not succeed")
            if args.operation != "watch" or load_manifest(path).status != "running":
                break
            time.sleep(5)
    except ValidationError as exc:
        for error in exc.errors(include_input=False):
            if error["loc"] == ("training", "method"):
                parser.error(error["msg"])
        parser.error("Invalid configuration or provider response")
    except ValueError as exc:
        parser.error(
            str(exc)
            if type(exc) is ValueError
            else "Invalid configuration or provider response"
        )
    except Exception as exc:
        parser.error(
            f"{type(exc).__name__}: check login, permissions and run ID. Inspect Jobs before retrying."
        )
