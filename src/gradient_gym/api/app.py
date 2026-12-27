"""Loopback-only application and validated event transport."""

import asyncio
import json
import secrets
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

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
from gradient_gym.config.models.recipe import Profile, Recipe, load_recipe
from gradient_gym.config.profiles import EffectiveProfile, resolve_profile
from gradient_gym.execution.diagnostics import probe
from gradient_gym.pipeline.analysis import analyze
from gradient_gym.pipeline.eligibility import Action, validate_operation
from gradient_gym.pipeline.history import (
    TERMINAL,
    cancel,
    details,
    evaluation_path,
    history,
)
from gradient_gym.pipeline.preparation import inspect
from gradient_gym.pipeline.submission import submit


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
    """Serve the built frontend from the API origin only."""
    app = FastAPI(docs_url=None, redoc_url=None)
    host = f"127.0.0.1:{port}"
    token = secrets.token_hex(32)

    roots = {"default": ROOT}
    if extra_root:
        roots["custom"] = extra_root.expanduser().resolve()

    def selected(root: str) -> Path:
        if root not in roots:
            raise HTTPException(400, "Select a configured output root")
        return roots[root]

    def resolve(key: str, root: str) -> Path:
        try:
            return locate(key, selected(root))
        except (ValueError, OSError) as exc:
            raise HTTPException(404, "Run unavailable in this root") from exc

    def safe(recipe: Recipe) -> None:
        if recipe.artifacts.output_dir is not None:
            raise HTTPException(
                400, "Select a configured root instead of entering a path"
            )

    from .jobs import register

    register(app, selected, resolve)

    @app.middleware("http")
    async def gate(request: Request, call_next):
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
        return history(selected(root))

    @app.post("/api/check")
    def check(recipe: Recipe) -> Row:
        safe(recipe)
        return recipe.model_dump()

    @app.post("/api/preview")
    def preview(job: Job, root: str = "default") -> Preview:
        safe(job.recipe)
        try:
            dest = selected(root)
            exp = job.recipe.experiment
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
        try:
            return {"errors": ExperimentReader(selected(root)).verify(key)}
        except (ValueError, OSError) as exc:
            raise HTTPException(400, "No valid sealed inventory") from exc

    @app.post("/api/comparisons")
    def compare(selection: Selection, root: str = "default") -> Row:
        try:
            return analyze(selected(root), selection.ids, selection.draws)
        except (KeyError, ValueError, OSError) as exc:
            raise HTTPException(400, f"Cannot compare: {exc}") from exc

    @app.post("/api/doctor")
    def doctor(recipe: Recipe) -> Row:
        try:
            return probe(recipe.execution)
        except Exception as e:
            raise HTTPException(400, str(e)) from e

    @app.post("/api/runs")
    def start(job: Job, root: str = "default") -> Row:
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
        return details(resolve(key, root))

    @app.post("/api/runs/{key}/recover")
    def recover_run(key: str, root: str = "default") -> Row:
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
        try:
            cancel(resolve(key, root))
        except Exception as exc:
            raise HTTPException(
                400, "Cancellation not confirmed. Refresh job status."
            ) from exc

    @app.get("/api/runs/{key}/inspect")
    def sample(key: str, count: int = 1, root: str = "default") -> list[Row]:
        return inspect(resolve(key, root), min(10, max(count, 1)))

    @app.get("/api/runs/{key}/report")
    def report(key: str, root: str = "default") -> FileResponse:
        return FileResponse(
            component(evaluation_path(resolve(key, root)), "report.md"),
            filename="comparison.md",
        )

    @app.get("/api/runs/{key}/stream")
    async def stream(
        key: str, request: Request, after: int = 0, root: str = "default"
    ) -> StreamingResponse:
        path = resolve(key, root)

        async def generate():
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
