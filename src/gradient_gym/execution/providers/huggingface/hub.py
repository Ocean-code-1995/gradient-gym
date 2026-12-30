"""Hub repository access is independent of GPU lifecycle operations."""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx
from huggingface_hub import constants
from huggingface_hub.errors import EntryNotFoundError

from ..contracts import ModelFile


def get_token() -> str | None:
    """Read the active local login only, without SDK OIDC or legacy env fallback."""
    try:
        return Path(constants.HF_TOKEN_PATH).read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return None
    except (OSError, UnicodeError):
        raise ValueError("Cannot read cached Hub login") from None


def coordinator_token() -> str | None:
    """Prefer explicit settings over the active Hub login."""
    from gradient_gym.config.credentials import settings, validated

    value = settings().coordinator
    return validated(value.get_secret_value() if value else None) or validated(
        get_token()
    )


def writer_token() -> str:
    """Keep coordinator authority off the worker."""
    from gradient_gym.config.credentials import settings, validated

    value = settings().writer
    secret = validated(value.get_secret_value() if value else None)
    if not secret or secret == coordinator_token():
        raise ValueError(
            "Set GG_HF_MODEL_TOKEN to a distinct fine-grained private model write token"
        )
    return secret


def identity(api: Any, token: str | None, check: bool) -> tuple[str, str | None]:
    """Return only an allowlisted state and a personal account name."""
    if not token:
        return "missing", None
    if not check:
        return "unchecked", None
    try:
        user = api.whoami(token=token)
        name = user["name"]
        if (
            user.get("type", "user") == "user"
            and re.fullmatch(r"[a-zA-Z0-9_-]+", name)
            and not name.startswith("hf_")
        ):
            return "verified", name
    except Exception as exc:
        if getattr(getattr(exc, "response", None), "status_code", None) in (401, 403):
            return "denied", None
    return "unavailable", None


def credential_status(api: Any, check: bool) -> dict[str, Any]:
    """Inspect roles independently without disclosing credentials or implying write access."""
    from gradient_gym.config.credentials import settings

    try:
        control = coordinator_token()
        coordinator, account = identity(api, control, check)
    except ValueError:
        coordinator, account = "invalid", None
    try:
        writer, owner = identity(
            api, writer_token() if settings().writer else None, check
        )
    except ValueError:
        writer, owner = "invalid", None
    if owner and account and owner != account:
        writer = "wrong_account"
    return {
        "version": 1,
        "coordinator": coordinator,
        "account": account,
        "writer": writer,
    }


def private_model(api: Any, repo: str, revision: str | None = None) -> Any:
    """Require the exact, private Hub destination."""
    info = api.model_info(repo, revision=revision, files_metadata=True)
    if (
        info.private is not True
        or info.id != repo
        or (revision and info.sha != revision)
    ):
        raise ValueError(
            "Expected an accessible private repository at the reviewed revision"
        )
    return info


@dataclass
class Hub:
    """Resolve immutable Hub inputs and inspect private output revisions."""

    api: Any

    def owner(self) -> str:
        """Require two distinct credentials belonging to the same personal account."""
        status = credential_status(self.api, True)
        if not status["account"] or status["writer"] != "verified":
            raise ValueError(
                "Check coordinator and distinct GG_HF_MODEL_TOKEN writer identities and permissions"
            )
        return str(status["account"])

    def create_private(self, repo: str) -> str:
        """Issue one POST; SDK 2.8 create_repo loops on concurrent-operation conflicts."""
        owner, slug = repo.split("/")
        try:
            response = httpx.post(
                "https://huggingface.co/api/repos/create",
                headers={"Authorization": "Bearer " + writer_token()},
                json={
                    "name": slug,
                    "organization": owner,
                    "type": "model",
                    "visibility": "private",
                },
                timeout=15,
                follow_redirects=False,
            )
        except Exception:
            return "unknown"
        if response.status_code == 409:
            return "conflict"
        if response.status_code in (401, 403):
            return "denied"
        if response.status_code not in (200, 201):
            return "unknown"
        try:
            self.output_revision(repo)
        except Exception:
            return "created_unverified"
        return "ready"

    def revision(self, name: str, revision: str, *, dataset: bool = False) -> str:
        """Resolve the reference against the correct model or dataset namespace."""
        lookup = self.api.dataset_info if dataset else self.api.model_info
        return lookup(name, revision=revision).sha

    def destinations(self, repo: str | None = None) -> dict[str, Any]:
        """List visible personal destinations or verify one without changing it."""
        if repo is not None:
            owner = repo.split("/")[0]
            return {
                "account": owner,
                "repo": repo,
                "revision": self.output_revision(repo),
            }
        owner = self.api.whoami()["name"]
        items = []
        for model in self.api.list_models(
            author=owner, expand=["private", "siblings"], limit=100
        ):
            if model.private is True and model.id.startswith(owner + "/"):
                files = model.siblings
                status = (
                    "unknown"
                    if files is None
                    else "occupied"
                    if any(f.rfilename != ".gitattributes" for f in files)
                    else "empty"
                )
                items.append({"repo": model.id, "status": status})
        return {"account": owner, "items": items}

    def output_revision(self, repo: str) -> str:
        """Require an empty, writable private repository before reviewing training."""
        if repo.split("/")[0] != self.owner():
            raise ValueError("Choose a repository in your personal namespace")
        info = private_model(self.api, repo)
        if not info.sha or info.siblings is None:
            raise ValueError("Cannot verify repository revision or contents")
        if any(f.rfilename != ".gitattributes" for f in info.siblings):
            raise ValueError("Use an empty private output repository")
        self.api.auth_check(repo_id=repo, write=True, token=writer_token())
        return info.sha

    def files(self, repo: str, revision: str) -> dict[str, ModelFile]:
        """Return file sizes and available LFS checksums at the exact private revision."""
        try:
            info = private_model(self.api, repo, revision)
        except EntryNotFoundError as exc:
            raise FileNotFoundError("Missing private model revision") from exc
        return {
            f.rfilename: ModelFile(f.size, f.lfs.sha256 if f.lfs else None)
            for f in info.siblings
        }

    def download(self, repo: str, name: str, revision: str, folder: Path) -> Path:
        """Fetch one file from the specified commit into the requested directory."""
        return Path(
            self.api.hf_hub_download(
                repo_id=repo, filename=name, revision=revision, local_dir=str(folder)
            )
        )
