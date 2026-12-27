"""Hub repository access is independent of GPU lifecycle operations."""

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from huggingface_hub import get_token
from huggingface_hub.errors import EntryNotFoundError

from ..contracts import ModelFile


def writer_token() -> str:
    """Never reuse the coordinator token on a worker."""
    secret = os.getenv("GG_HF_MODEL_TOKEN")
    if not secret or secret == get_token():
        raise ValueError(
            "Set GG_HF_MODEL_TOKEN to a distinct fine-grained private model write token"
        )
    return secret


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

    def revision(self, name: str, revision: str, *, dataset: bool = False) -> str:
        """Resolve the reference against the correct model or dataset namespace."""
        lookup = self.api.dataset_info if dataset else self.api.model_info
        return lookup(name, revision=revision).sha

    def output_revision(self, repo: str) -> str:
        """Require an empty, writable private repository before reviewing training."""
        info = private_model(self.api, repo)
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
