"""Authenticated local endpoints for the shared remote coordinator."""

from collections.abc import Callable
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel, Field

from gradient_gym.artifacts.storage import Row
from gradient_gym.execution.providers import catalogs
from gradient_gym.execution.providers.huggingface import client, readiness
from gradient_gym.execution.providers.huggingface.hub import Hub
from gradient_gym.pipeline.failure_analysis import Action as Inspection
from gradient_gym.pipeline.failure_analysis import breakdown
from gradient_gym.pipeline.job_diagnostics import DiagnosticTail
from gradient_gym.pipeline.provisioning import Provisioning
from gradient_gym.pipeline.quotes import Request, review
from gradient_gym.pipeline.remote import archived_diagnostics, submit_remote, sync
from gradient_gym.pipeline.remote_results import download
from gradient_gym.pipeline.scoring_recovery import Action, recover_scoring


class IdentityCheck(BaseModel):
    """Require explicit opt-in before contacting the Hub."""

    check: bool = False


class Proposal(BaseModel, extra="forbid"):
    """Keep user-entered name separate from expected account."""

    account: str
    slug: str


class Creation(BaseModel, extra="forbid"):
    """Confirm exactly one reviewed personal model repository."""

    ticket: str
    repo: str


def repository() -> Hub:
    """Use only the configured personal Hub adapter."""
    hub = client().repository
    if not isinstance(hub, Hub):
        raise ValueError("Repository discovery unavailable")
    return hub


class Destination(BaseModel):
    """Request personal discovery, or an explicit write-permission check."""

    repo: str | None = Field(
        None, pattern=r"^[a-zA-Z0-9_-]+/[a-zA-Z0-9][-a-zA-Z0-9_.]{0,94}$"
    )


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
    approvals = Provisioning()

    @app.post("/api/benchmark/local-review")
    def local_review(body: Request, root: str = "default") -> Row:
        """Validate both local models and scoring dependencies."""
        from gradient_gym.pipeline.benchmark_run import review_local

        return safe(lambda: review_local(selected(root), body))

    @app.post("/api/benchmark/local-start")
    def local_start(body: Approval, root: str = "default") -> Row:
        """Launch only a matching local comparison."""
        from gradient_gym.pipeline.benchmark_run import start_local

        return safe(
            lambda: {"id": start_local(selected(root), body.request, body.approval)}
        )

    @app.post("/api/benchmark/{key}/scoring/{action}")
    def scoring(key: str, action: Action, root: str = "default") -> Row:
        """Check or recover scoring without accepting provider paths."""
        return safe(
            lambda: recover_scoring(
                resolve(key, root), action, client() if action == "restore" else None
            )
        )

    @app.post("/api/benchmark/{key}/diagnostics/{action}")
    def diagnostics(
        key: str,
        action: Inspection,
        response: Response,
        index: int = -1,
        root: str = "default",
    ) -> Row:
        """Only an authenticated explicit reveal returns a private excerpt."""
        response.headers["Cache-Control"] = "private, no-store"
        return safe(lambda: breakdown(resolve(key, root), action, index))

    @app.get("/api/benchmark/models")
    def benchmark_models(root: str = "default") -> list[Row]:
        """List evaluation inputs without allocating resources."""
        from gradient_gym.pipeline.benchmark_models import catalog

        return catalog(selected(root))

    @app.post("/api/jobs/credentials")
    def credentials(body: IdentityCheck) -> Row:
        """Report presence or explicitly verify personal identities."""
        return safe(lambda: readiness(body.check))

    @app.post("/api/jobs/repositories/review")
    def propose(body: Proposal, root: str = "default") -> Row:
        """Review an immutable private destination; never start compute."""
        return safe(
            lambda: approvals.review(
                repository(), str(selected(root)), body.slug, body.account
            )
        )

    @app.post("/api/jobs/repositories/create")
    def create(body: Creation, root: str = "default") -> Row:
        """Consume this dashboard session's one-shot approval."""
        return safe(
            lambda: approvals.confirm(
                repository(), str(selected(root)), body.repo, body.ticket
            )
        )

    @app.post("/api/jobs/destinations")
    def destinations(body: Destination) -> Row:
        """Inspect private output metadata without creating a repo or allocating compute."""
        return safe(lambda: repository().destinations(body.repo))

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

    @app.get("/api/jobs/{key}/optimization")
    def optimization(key: str, root: str = "default") -> Row:
        """Read local diagnostics without polling the provider."""
        from gradient_gym.artifacts import ExperimentReader

        return safe(lambda: ExperimentReader(selected(root)).optimization(key))

    @app.get("/api/jobs/{key}/resources")
    def samples(key: str, root: str = "default", seconds: int = 0) -> Row:
        """Return local live or archived measurements only."""
        from gradient_gym.artifacts import ExperimentReader

        return safe(
            lambda: ExperimentReader(selected(root)).read_resources(key, seconds)
        )

    @app.post("/api/jobs/{key}/sync")
    def refresh(key: str, root: str = "default", diagnostics: bool = False) -> Row:
        """Reconcile a registered attempt without starting another job."""
        tail = DiagnosticTail() if diagnostics else None
        result = safe(
            lambda: {
                "state": sync(client(), resolve(key, root), diagnostics=tail)["state"]
            }
        )
        if tail:
            result["diagnostics"] = tail.snapshot()
        return result

    @app.post("/api/jobs/{key}/diagnostics")
    def archived(key: str, root: str = "default") -> Row:
        """Read sanitized diagnostics without polling or mutating a completed job."""
        return safe(lambda: archived_diagnostics(client(), resolve(key, root)))

    @app.post("/api/jobs/{key}/download")
    def fetch(key: str, root: str = "default", adapter: bool = False) -> Row:
        """Download the verified remote candidate and return its root-relative path."""
        return safe(
            lambda: {
                "path": str(
                    download(client(), resolve(key, root), adapter=adapter).relative_to(
                        selected(root)
                    )
                )
            }
        )
