"""Keep mutable display fields outside immutable mask fingerprints."""

from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from gradient_gym.artifacts.layout import component
from gradient_gym.artifacts.storage import Row, read, save

from .policies import stored


class Label(BaseModel):
    """Describe a selection without changing the training recipe."""

    model_config = ConfigDict(strict=True, extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=500)
    archived: bool = False


def annotated(root: Path, key: str, label: Label | None = None) -> Row:
    """Validate ownership before reading or replacing a label."""
    selection = stored(root, key)
    path = component(root, "selection-labels/" + key + ".json")
    if label:
        save(path, label.model_dump())
    metadata = Label.model_validate(read(path)) if path.exists() else None
    return {
        **selection,
        "id": key,
        "label": metadata.model_dump() if metadata else None,
    }
