"""Loopback-only application and validated event transport."""

import asyncio
import json
import secrets
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from gradient_gym.artifacts.storage import Row, events, read, run_path
from gradient_gym.config.models.recipe import Profile, Recipe, load_recipe
from gradient_gym.execution.hardware import probe
from gradient_gym.pipeline.experiment import submit
from gradient_gym.pipeline.history import (
    TERMINAL,
    cancel,
    details,
    evaluation_path,
    history,
)
from gradient_gym.pipeline.preparation import inspect


class Job(BaseModel):
    """A single idempotent request."""

    recipe: Recipe
    profile: Profile
    action: Literal[
        "run", "validate", "prepare", "baseline", "resume", "evaluate", "fresh"
    ]
    key: str
    source: str | None = None


def build(port: int) -> FastAPI:
    """Serve the built frontend from the API origin only."""
    app = FastAPI(docs_url=None, redoc_url=None)
    host = f"127.0.0.1:{port}"
    token = secrets.token_hex(32)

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
            "recipe": load_recipe(
                Path("configs/experiments/mbpp-sft.yaml")
            ).model_dump(),
        }

    @app.get("/api/runs")
    def runs() -> list[Row]:
        return history()

    @app.post("/api/check")
    def check(recipe: Recipe) -> Row:
        return recipe.model_dump()

    @app.post("/api/doctor")
    def doctor(recipe: Recipe) -> Row:
        try:
            return probe(recipe.execution)
        except Exception as e:
            raise HTTPException(400, str(e)) from e

    @app.post("/api/runs")
    def start(job: Job) -> Row:
        try:
            if job.action in ("evaluate", "fresh", "resume"):
                if not job.source:
                    raise ValueError("Choose a saved run")
                path = run_path(job.source)
                prior = read(path / "request.json")
                if (
                    not (
                        path
                        / ("prepared.json" if job.action == "resume" else "candidate")
                    ).exists()
                    or prior["profile"] != job.profile
                    or prior["recipe"] != job.recipe.model_dump()
                ):
                    raise ValueError("Saved candidate or settings mismatch")
            elif job.source or job.profile == "smoke" and job.action != "run":
                raise ValueError("Invalid request")
            return {
                "id": submit(
                    job.recipe, job.profile, job.action, job.key, job.source
                ).name
            }
        except (ValueError, OSError) as e:
            raise HTTPException(400, str(e)) from e

    @app.get("/api/runs/{key}")
    def detail(key: str) -> Row:
        return details(run_path(key))

    @app.post("/api/runs/{key}/cancel")
    def stop(key: str) -> None:
        cancel(run_path(key))

    @app.get("/api/runs/{key}/inspect")
    def sample(key: str, count: int = 1) -> list[Row]:
        return inspect(run_path(key), min(10, max(count, 1)))

    @app.get("/api/runs/{key}/report")
    def report(key: str) -> FileResponse:
        return FileResponse(
            evaluation_path(run_path(key)) / "report.md", filename="comparison.md"
        )

    @app.get("/api/runs/{key}/stream")
    async def stream(key: str, request: Request, after: int = 0) -> StreamingResponse:
        path = run_path(key)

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
