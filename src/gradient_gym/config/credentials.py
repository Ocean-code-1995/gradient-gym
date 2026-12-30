"""Local coordinator secrets, independent of serializable experiment settings."""

import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class HuggingFaceSettings(BaseSettings):
    """Read only explicit coordinator configuration, never export it to workers."""

    model_config = SettingsConfigDict(
        case_sensitive=True,
        extra="ignore",
        env_file_encoding="utf-8",
        hide_input_in_errors=True,
    )
    coordinator: SecretStr | None = Field(
        None, validation_alias="HF_TOKEN", exclude=True, repr=False
    )
    writer: SecretStr | None = Field(
        None, validation_alias="GG_HF_MODEL_TOKEN", exclude=True, repr=False
    )


def load_settings(path: Path | None = None, **overrides: str) -> HuggingFaceSettings:
    """Read explicit inputs above the environment and a trusted optional file."""
    options: dict[str, Any] = {"_env_file": path, **overrides}
    return HuggingFaceSettings(**options)


@lru_cache(maxsize=1)
def settings() -> HuggingFaceSettings:
    """Resolve only a source checkout's dotenv, irrespective of the launch directory."""
    root = Path(__file__).resolve().parents[3]
    path = root / ".env"
    checkout = (
        (root / ".git").exists()
        and (root / "pyproject.toml").is_file()
        and (root / "src/gradient_gym/config/credentials.py").resolve()
        == Path(__file__).resolve()
    )
    try:
        return load_settings(path if checkout and not path.is_symlink() else None)
    except Exception:
        raise ValueError("Cannot read local Hugging Face settings") from None


def validated(value: str | None) -> str | None:
    """Validate only the requested role; empty credentials are absent."""
    if not value:
        return None
    if not re.fullmatch(r"hf_[a-zA-Z0-9]+", value) or value.lower() in {
        "hf_placeholder",
        "hf_changeme",
        "hf_example",
        "hf_yourtoken",
        "hf_xxx",
    }:
        raise ValueError("Invalid Hugging Face credential format")
    return value
