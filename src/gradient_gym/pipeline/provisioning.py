"""One-shot private destination approvals, unrelated to paid job approvals."""

import re
import secrets
import time
from threading import Lock
from typing import Any

from gradient_gym.execution.providers.huggingface.hub import Hub


class Provisioning:
    """Hold short-lived approvals only for this local dashboard session or CLI invocation."""

    def __init__(self) -> None:
        """Start with no reusable approvals or active writes."""
        self._lock = Lock()
        self._pending: dict[str, tuple[str, str, float]] = {}
        self._active: set[str] = set()

    def review(
        self, hub: Hub, root: str, slug: str, account: str | None = None
    ) -> dict[str, Any]:
        """Bind the exact private model ID to both identities, without writing."""
        if (
            not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,94}", slug)
            or slug.endswith((".", "-", ".git"))
            or ".." in slug
            or "--" in slug
            or "hf_" in slug.lower()
        ):
            raise ValueError(
                "Use a simple model name without an owner, spaces, trailing punctuation or repeated dots or dashes"
            )
        owner = hub.owner()
        if account is not None and account != owner:
            raise ValueError("Account changed; refresh credentials")
        repo = owner + "/" + slug
        ticket = secrets.token_urlsafe(32)
        with self._lock:
            now = time.monotonic()
            self._pending = {
                k: v for k, v in self._pending.items() if v[2] > now and v[1] != repo
            }
            if repo in self._active or len(self._pending) >= 128:
                raise ValueError(
                    "Creation busy; check the destination before continuing"
                )
            self._pending[ticket] = (root, repo, now + 120)
        return {"version": 1, "repo": repo, "ticket": ticket}

    def confirm(self, hub: Hub, root: str, repo: str, ticket: str) -> dict[str, Any]:
        """Consume before I/O; never repeat a write after a lost response."""
        with self._lock:
            approval = self._pending.pop(ticket, None)
            if (
                not approval
                or approval[:2] != (root, repo)
                or approval[2] <= time.monotonic()
                or repo in self._active
            ):
                raise ValueError("Review the exact destination again")
            self._active.add(repo)
        try:
            if hub.owner() != repo.split("/")[0] or approval[2] <= time.monotonic():
                raise ValueError("Account changed or review expired")
            return {"version": 1, "repo": repo, "state": hub.create_private(repo)}
        finally:
            with self._lock:
                self._active.remove(repo)
