"""Loopback-only application and validated event transport."""

import asyncio
import json
import secrets
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.middleware.base import RequestResponseEndpoint

from gradient_gym.analysis.settings import AnalysisConfig
from gradient_gym.artifacts.layout import (
    ROOT,
    check_destination,
    component,
    locate,
    slug,
    stamp,
)
from gradient_gym.artifacts.reader import ExperimentReader
from gradient_gym.artifacts.storage import Row, events
from gradient_gym.artifacts.writer import validate_identity
from gradient_gym.config.models.lora import LoRA
from gradient_gym.config.models.recipe import Profile, Recipe, load_recipe
from gradient_gym.config.profiles import EffectiveProfile, resolve_profile
from gradient_gym.execution.diagnostics import probe
from gradient_gym.model_analysis.spectrum import Scan, catalog, reopen
from gradient_gym.model_analysis.spectrum import analyze as scan_model
from gradient_gym.models.library import Request as LibraryRequest
from gradient_gym.models.library import listing, operate
from gradient_gym.pipeline.analysis import analyze
from gradient_gym.pipeline.comparison_workspace import Comparison, workspace
from gradient_gym.pipeline.drafts import Draft, differences, drafts, duplicate, persist
from gradient_gym.pipeline.eligibility import Action, validate_operation
from gradient_gym.pipeline.history import (
    TERMINAL,
    cancel,
    details,
    evaluation_path,
    history,
)
from gradient_gym.pipeline.preparation import inspect
from gradient_gym.pipeline.statistics import statistics_report
from gradient_gym.pipeline.submission import submit
from gradient_gym.selection.labels import Label, annotated
from gradient_gym.selection.policies import Policy
from gradient_gym.selection.policies import resolve as resolve_selection


class Selection(BaseModel):
    """Select persisted evaluations, not arbitrary file paths."""

    ids: list[str]
    draws: Literal[5000, 10000] = 5000


class Preview(BaseModel):
    """Local destination, available bytes and the effective experiment schedule."""

    path: str
    free: int
    warning: str
    effective: EffectiveProfile


class Job(BaseModel):
    """A single idempotent request."""

    recipe: Recipe
    profile: Profile
    effective: EffectiveProfile | None = None
    action: Action
    key: str
    source: str | None = None


def build(port: int, extra_root: Path | None = None) -> FastAPI:
    """Build the loopback dashboard API with per-session write protection.

    Args:
        port: Port expected in the request host and local browser origin.
        extra_root: Optional trusted storage location exposed by alias.

    Returns:
        FastAPI application serving the dashboard when a build is available.
    """
    app = FastAPI(docs_url=None, redoc_url=None)
    host = f"127.0.0.1:{port}"
    token = secrets.token_hex(32)

    roots = {"default": ROOT}
    if extra_root:
        roots["custom"] = extra_root.expanduser().resolve()

    def selected(root: str) -> Path:
        """Allow only storage aliases configured at server startup."""
        if root not in roots:
            raise HTTPException(400, "Select a configured output root")
        return roots[root]

    def resolve(key: str, root: str) -> Path:
        """Translate an unavailable run in the selected namespace into HTTP 404."""
        try:
            return locate(key, selected(root))
        except (ValueError, OSError) as exc:
            raise HTTPException(404, "Run unavailable in this root") from exc

    def safe(recipe: Recipe) -> None:
        """Reject browser-supplied filesystem destinations."""
        if recipe.artifacts.output_dir is not None:
            raise HTTPException(
                400, "Select a configured root instead of entering a path"
            )

    from gradient_gym.artifacts.scoring_receipts import sweep

    from .jobs import register

    for directory in roots.values():
        sweep(directory)
    register(app, selected, resolve)

    @app.post("/api/continue/{key}")
    def continue_training(key: str, root: str = "default") -> Row:
        """Verify a training parent and return an unsubmitted local recipe."""
        from gradient_gym.pipeline.lineage import continuation

        try:
            return continuation(selected(root), key).model_dump()
        except (KeyError, ValueError, OSError) as exc:
            raise HTTPException(
                400,
                "Verify local training weights or download a completed private checkpoint first",
            ) from exc

    @app.get("/api/datasets")
    def dataset_choices() -> list[str]:
        """List local input names without reading examples or following links."""
        base = Path("data")
        choices = ["training-agents-course/mbpp-teacher-traces"]
        if not base.is_symlink():
            choices.extend(
                sorted(
                    p.relative_to(base).as_posix()
                    for p in base.rglob("*.jsonl")
                    if not p.is_symlink()
                    and p.is_file()
                    and not any(part.startswith(".") for part in p.parts)
                )
            )
        return choices

    @app.get("/api/drafts")
    def list_drafts(root: str = "default") -> list[Row]:
        """List workspace drafts independently from immutable runs."""
        return drafts(selected(root))

    @app.post("/api/drafts")
    def save_draft(draft: Draft, root: str = "default", discard: bool = False) -> Row:
        """Apply a versioned edit or discard."""
        try:
            return persist(selected(root), draft, discard)
        except (OSError, ValueError) as exc:
            raise HTTPException(
                409,
                "Cannot save draft. Check references, remove credentials or reload the latest version.",
            ) from exc

    @app.post("/api/duplicate/{key}")
    def copy_run(key: str, root: str = "default") -> Draft:
        """Start a fresh configuration from saved inputs."""
        try:
            return duplicate(selected(root), key)
        except (ValueError, OSError, KeyError) as exc:
            raise HTTPException(422, "Original recipe unavailable") from exc

    @app.post("/api/differences")
    def compare_inputs(draft: Draft, root: str = "default") -> Row:
        """Show effective input changes before launch."""
        try:
            return differences(selected(root), draft)
        except (ValueError, OSError, KeyError) as exc:
            raise HTTPException(422, "Original recipe unavailable") from exc

    @app.post("/api/builder")
    def builder(recipe: Recipe, profile: Profile, root: str = "default") -> Row:
        """Validate a draft without acquiring provider resources."""
        from gradient_gym.pipeline.builder import preview

        try:
            if recipe.experiment.name.strip():
                validate_identity(
                    selected(root),
                    recipe.experiment.name,
                    recipe.experiment.run_name or "training",
                )
            return preview(
                recipe, profile, load_recipe(Path("configs/experiments/mbpp-hf.yaml"))
            )
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc

    @app.get("/api/models")
    def models(root: str = "default") -> list[Row]:
        """Read the local model catalog."""
        return listing(selected(root))

    @app.post("/api/models")
    def model_operation(request: LibraryRequest, root: str = "default") -> Row:
        """Apply a scoped model operation after session authentication."""
        try:
            return operate(selected(root), request)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        except Exception as exc:
            raise HTTPException(
                400, "Model operation failed; check access, availability and storage"
            ) from exc

    @app.get("/api/selections")
    def masks(root: str = "default") -> list[Row]:
        """List available verified local masks for a new experiment."""
        folder = selected(root)
        return [
            annotated(folder, p.stem) for p in (folder / "selections").glob("*.json")
        ]

    @app.post("/api/selections/{key}")
    def label_selection(key: str, label: Label, root: str = "default") -> Row:
        """Name or archive a verified selection without modifying its mask."""
        try:
            return annotated(selected(root), key, label)
        except (ValueError, OSError) as exc:
            raise HTTPException(400, "Invalid selection or label") from exc

    @app.post("/api/selections")
    def selections(policy: Policy, root: str = "default", persist: bool = False) -> Row:
        """Preview or explicitly persist a mask without enabling training."""
        try:
            return resolve_selection(selected(root), policy, persist)
        except (OSError, KeyError, ValueError) as exc:
            raise HTTPException(
                400,
                str(exc)
                if isinstance(exc, ValueError)
                else "Missing selection or scan",
            ) from exc

    @app.post("/api/lora/preview")
    def adapter_preview(scan: Scan, policy: LoRA, root: str = "default") -> Row:
        """Inspect local projection metadata without opening a training job."""
        from gradient_gym.pipeline.lora_preview import preview as adapters

        try:
            return adapters(selected(root), scan, policy)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        except Exception as exc:
            raise HTTPException(
                400, "Download the pinned model before configuring LoRA"
            ) from exc

    @app.get("/api/scans")
    def scans(root: str = "default") -> list[str]:
        """List saved model scans in the selected root."""
        return sorted(p.stem for p in catalog(selected(root)).glob("*.json"))

    @app.post("/api/scans/{key}/preview")
    def budget(key: str, percent: int, embeddings: bool, root: str = "default") -> Row:
        """Preview only, never dispatch training."""
        from gradient_gym.selection.preview import preview

        try:
            return preview(reopen(selected(root), key), percent, embeddings)
        except (ValueError, OSError, KeyError) as exc:
            raise HTTPException(400, "Check analysis and cutoff") from exc

    @app.get("/api/scans/{key}")
    def scan_result(key: str, root: str = "default") -> Row:
        """Verify and reopen a saved model scan."""
        try:
            return reopen(selected(root), key)
        except (ValueError, OSError, KeyError) as exc:
            raise HTTPException(400, "Invalid or missing scan") from exc

    @app.post("/api/scans")
    def scan_weights(request: Scan, root: str = "default") -> Row:
        """Analyze an already cached immutable model on the selected device."""
        try:
            return scan_model(selected(root), request)
        except Exception as exc:
            raise HTTPException(
                400, "Scan failed: check cached weights, device and memory limit"
            ) from exc

    @app.middleware("http")
    async def gate(request: Request, call_next: RequestResponseEndpoint) -> Response:
        """Check the loopback host and require matching origin and token for non-GET requests."""
        if request.headers.get("host") != host:
            return JSONResponse({"detail": "Wrong host"}, 403)
        if request.method != "GET" and (
            request.headers.get("origin") != "http://" + host
            or not secrets.compare_digest(request.headers.get("x-gg", ""), token)
        ):
            return JSONResponse({"detail": "Refresh your local session"}, 403)
        response = await call_next(request)
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/api/session")
    def session() -> Row:
        """Return session settings, configured storage aliases and recipe presets."""
        return {
            "token": token,
            "roots": {
                k: ("Local runs" if k == "default" else f"Custom · {v.name}")
                for k, v in roots.items()
            },
            "remote_preset": load_recipe(
                Path("configs/experiments/mbpp-hf.yaml")
            ).model_dump(),
            "recipe": load_recipe(
                Path("configs/experiments/mbpp-sft.yaml")
            ).model_dump(),
        }

    @app.get("/api/runs")
    def runs(root: str = "default") -> list[Row]:
        """List jobs in the selected root, newest first."""
        return history(selected(root))

    @app.post("/api/check")
    def check(recipe: Recipe) -> Row:
        """Validate recipe structure without checking run eligibility or launching work."""
        safe(recipe)
        return recipe.model_dump()

    @app.post("/api/preview")
    def preview(job: Job, root: str = "default") -> Preview:
        """Check local eligibility and preview the destination without reserving a run."""
        safe(job.recipe)
        try:
            dest = selected(root)
            exp = job.recipe.experiment
            validate_identity(dest, exp.name, exp.run_name or job.action)
            relative = f"{slug(exp.name)}/runs/{stamp(datetime.now(UTC), exp.run_name or job.action, job.key)}"
            component(dest, relative)
            free, warning = check_destination(dest)
            return Preview(
                path=relative,
                free=free,
                warning=warning,
                effective=validate_operation(
                    dest, job.recipe, job.profile, job.action, job.source
                ),
            )
        except (OSError, ValueError) as exc:
            raise HTTPException(400, str(exc)) from exc

    @app.get("/api/runs/{key}/verify")
    def verify(key: str, root: str = "default") -> Row:
        """List integrity errors for a sealed run and its evaluations."""
        try:
            return {"errors": ExperimentReader(selected(root)).verify(key)}
        except (ValueError, OSError) as exc:
            raise HTTPException(400, "No valid sealed inventory") from exc

    @app.post("/api/runs/{key}/observations")
    def inspect_observations(
        key: str, task: int | None = None, offset: int = 0, root: str = "default"
    ) -> Response:
        """Serve one verified task page or a session-protected Parquet download."""
        from gradient_gym.pipeline.observations import (
            attempt_page,
            observations,
            parquet_bytes,
        )

        try:
            if offset < 0:
                raise ValueError("Negative offset")
            rows = observations(resolve(key, root))
            if task is not None:
                return JSONResponse(attempt_page(rows, task, offset))
            return Response(
                parquet_bytes(rows),
                media_type="application/vnd.apache.parquet",
                headers={
                    "Content-Disposition": "attachment; filename=attempts.parquet"
                },
            )
        except (ValueError, TypeError, KeyError, OSError, OverflowError) as exc:
            raise HTTPException(
                400,
                "No verified paired attempts available. Check the evidence and protocol.",
            ) from exc

    @app.post("/api/runs/{key}/analysis")
    def statistics(
        key: str,
        body: AnalysisConfig | None = None,
        root: str = "default",
        persist: bool = False,
    ) -> Row:
        """Preview statistics by default. Save only on a separate explicit request."""
        try:
            return statistics_report(
                resolve(key, root), body.statistics if body else None, persist=persist
            )
        except (ValueError, TypeError, KeyError, OSError) as exc:
            raise HTTPException(
                400,
                "Analysis unavailable. Incomplete or damaged evidence: verify the evaluation and its protocol.",
            ) from exc

    @app.post("/api/comparisons/resolve")
    def resolve_comparison(
        body: Comparison, root: str = "default", persist: bool = False
    ) -> Row:
        """Inspect pinned checkpoints locally; only explicit analysis saves may write."""
        try:
            return workspace(selected(root), body, persist=persist)
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
            raise HTTPException(
                400, "Check the selected checkpoints and saved evidence."
            ) from exc

    @app.post("/api/contrasts")
    def contrast(selection: Selection, root: str = "default") -> Row:
        """Compare saved runs directly without dispatching new jobs."""
        from gradient_gym.pipeline.contrasts import contrasts

        try:
            return contrasts(selected(root), selection.ids, selection.draws)
        except (KeyError, ValueError, OSError) as exc:
            raise HTTPException(
                400, "Choose distinct runs and one evaluation per checkpoint"
            ) from exc

    @app.post("/api/comparisons")
    def compare(selection: Selection, root: str = "default") -> Row:
        """Create a new comparison from recorded scores without rerunning inference."""
        try:
            return analyze(selected(root), selection.ids, selection.draws)
        except (KeyError, ValueError, OSError) as exc:
            raise HTTPException(400, f"Cannot compare: {exc}") from exc

    @app.post("/api/doctor")
    def doctor(recipe: Recipe) -> Row:
        """Probe local placement or validate remote settings without submitting a job."""
        try:
            return probe(recipe.execution)
        except Exception as e:
            raise HTTPException(400, str(e)) from e

    @app.post("/api/runs")
    def start(job: Job, root: str = "default") -> Row:
        """Register a local action by request ID and return without waiting for completion."""
        safe(job.recipe)
        try:
            if job.effective is not None and job.effective != resolve_profile(
                job.recipe, job.profile
            ):
                raise ValueError("Profile changed. Review settings again.")
            submit(
                job.recipe, job.profile, job.action, job.key, job.source, selected(root)
            )
            return {"id": job.key}
        except (ValueError, OSError) as e:
            raise HTTPException(400, str(e)) from e

    @app.get("/api/runs/{key}")
    def detail(key: str, root: str = "default") -> Row:
        """Read run state and event history for dashboard replay."""
        return details(resolve(key, root))

    @app.post("/api/runs/{key}/recover")
    def recover_run(key: str, root: str = "default") -> Row:
        """Retry local publication after worker exit, without restarting computation."""
        from gradient_gym.artifacts.writer import recover

        try:
            return {"status": recover(resolve(key, root))}
        except (ValueError, OSError) as exc:
            raise HTTPException(
                400,
                "Cannot recover: worker is active or local process information is missing",
            ) from exc

    @app.post("/api/runs/{key}/cancel")
    def stop(key: str, root: str = "default") -> None:
        """Request cancellation and refresh status to confirm the outcome."""
        try:
            cancel(resolve(key, root))
        except Exception as exc:
            raise HTTPException(
                400, "Cancellation not confirmed. Refresh job status."
            ) from exc

    @app.get("/api/runs/{key}/inspect")
    def sample(key: str, count: int = 1, root: str = "default") -> list[Row]:
        """Display up to ten examples from verified prepared data."""
        return inspect(resolve(key, root), min(10, max(count, 1)))

    @app.get("/api/runs/{key}/report")
    def report(key: str, root: str = "default") -> FileResponse:
        """Download the recorded evaluation report as Markdown."""
        return FileResponse(
            component(evaluation_path(resolve(key, root)), "report.md"),
            filename="comparison.md",
        )

    @app.get("/api/runs/{key}/stream")
    async def stream(
        key: str, request: Request, after: int = 0, root: str = "default"
    ) -> StreamingResponse:
        """Stream committed events after the greater of after and Last-Event-ID.

        Cursors are event IDs, not optimizer steps. Disconnecting closes only
        the subscription; reconnect with the last seen ID to resume.
        """
        path = resolve(key, root)

        async def generate() -> AsyncIterator[str]:
            """Stop polling after client disconnect or delivery of a terminal event."""
            cursor = max(int(request.headers.get("last-event-id", "0")), after)
            while not await request.is_disconnected():
                for row in await asyncio.to_thread(events, path, cursor):
                    cursor = row["id"]
                    yield f"id: {cursor}\ndata: {json.dumps(row)}\n\n"
                    if row.get("status") in TERMINAL:
                        return
                await asyncio.sleep(0.35)

        return StreamingResponse(generate(), media_type="text/event-stream")

    if Path("dashboard/dist").exists():
        app.mount("/", StaticFiles(directory="dashboard/dist", html=True))
    return app
