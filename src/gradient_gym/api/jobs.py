"""Authenticated local endpoints for the shared remote coordinator."""

from collections.abc import Callable
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from gradient_gym.artifacts.storage import Row
from gradient_gym.execution.providers import catalogs
from gradient_gym.execution.providers.huggingface import client
from gradient_gym.pipeline.quotes import Request, review
from gradient_gym.pipeline.remote import submit_remote, sync
from gradient_gym.pipeline.remote_results import download


class Approval(BaseModel):
    """Pair a stage request with the approval digest returned by review."""

    request: Request
    approval: str = Field(pattern=r"^[a-f0-9]{64}$")


def safe(call: Callable[[], Row]) -> Row:
    """Translate rejected requests to HTTP 400 and unexpected provider failures to 502."""
    try:
        return call()
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(
            400, str(exc) if type(exc) is ValueError else "Invalid remote response"
        ) from exc
    except Exception as exc:
        raise HTTPException(
            502,
            "HF request unavailable. Check login, permissions and connection. Inspect Jobs before retrying.",
        ) from exc


def register(
    app: FastAPI, selected: Callable[[str], Path], resolve: Callable[[str, str], Path]
) -> None:
    """Register remote operations behind the dashboard's local session checks."""

    @app.post("/api/jobs/catalog")
    def machines() -> Row:
        """Refresh provider offers without allocating hardware."""
        return catalogs(
            {
                "local": lambda: {"offers": []},
                "huggingface": lambda: client().discovery.catalog().model_dump(),
            }
        )

    @app.post("/api/jobs/review")
    def preview(body: Request, root: str = "default") -> Row:
        """Review cost and eligibility for one stage without submitting it."""
        return safe(lambda: review(client(), selected(root), body)[0])

    @app.post("/api/jobs/start")
    def start(body: Approval, root: str = "default") -> Row:
        """Submit one approved paid stage or return its existing local request ID."""
        return safe(
            lambda: {
                "id": submit_remote(
                    client(), selected(root), body.request, body.approval
                )
            }
        )

    @app.get("/api/jobs/{key}/resources")
    def samples(key: str, root: str = "default", seconds: int = 0) -> Row:
        """Return local live or archived measurements only."""
        from gradient_gym.artifacts import ExperimentReader

        return safe(
            lambda: ExperimentReader(selected(root)).read_resources(key, seconds)
        )

    @app.post("/api/jobs/{key}/sync")
    def refresh(key: str, root: str = "default") -> Row:
        """Reconcile a registered attempt without starting another job."""
        return safe(lambda: {"state": sync(client(), resolve(key, root))["state"]})

    @app.post("/api/jobs/{key}/download")
    def fetch(key: str, root: str = "default") -> Row:
        """Download the verified remote candidate and return its root-relative path."""
        return safe(
            lambda: {
                "path": str(
                    download(client(), resolve(key, root)).relative_to(selected(root))
                )
            }
        )
