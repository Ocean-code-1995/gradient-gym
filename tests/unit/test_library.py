from pathlib import Path

import pytest

from gradient_gym.artifacts.storage import save
from gradient_gym.models.library import Request, folder, operate, source


def test_local_removal(tmp_path: Path) -> None:
    name = "Qwen/Qwen3-1.7B"
    revision = "a" * 40
    dest = folder(tmp_path, name, revision)
    save(dest / "receipt.json", {"name": name, "revision": revision, "size": 10})
    save(dest / "weights/config.json", {})
    req = Request(name=name, revision=revision, action="preview")

    def confirm() -> Request:
        return req.model_copy(
            update={
                "action": "delete",
                "confirmation": operate(tmp_path, req)["confirmation"],
            }
        )

    assert source(name, revision, tmp_path) == str(dest / "weights")
    stale = confirm()
    save(dest / "weights/new.json", {})
    with pytest.raises(ValueError):
        operate(tmp_path, stale)
    target = tmp_path / "untouched"
    save(target, {})
    link = dest / "weights/link"
    link.symlink_to(target)
    with pytest.raises(ValueError):
        confirm()
    link.unlink()
    operate(tmp_path, confirm())
    assert not dest.exists() and target.exists()
