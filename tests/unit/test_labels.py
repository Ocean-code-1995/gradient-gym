from pathlib import Path

import pytest

from gradient_gym.artifacts.storage import digest, read, save
from gradient_gym.selection.labels import Label, annotated


def test_label_identity(tmp_path: Path) -> None:
    mask = {"names": ["q"], "mask": "test"}
    key = digest(mask)
    path = tmp_path / "selections" / (key + ".json")
    save(path, mask)
    assert annotated(tmp_path, key)["label"] is None
    annotated(tmp_path, key, Label(name="Ranked", archived=True))
    assert annotated(tmp_path, key)["label"]["archived"]
    assert annotated(tmp_path, key, Label(name="New"))["id"] == key
    assert read(path) == mask
    with pytest.raises(ValueError):
        annotated(tmp_path, "../bad", Label(name="New"))
