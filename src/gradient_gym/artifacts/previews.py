"""Bound opt-in excerpts in a disjoint, expiring local cache."""

import time
import uuid
from pathlib import Path

from . import scoring_receipts as cache
from .layout import component, identity
from .storage import Row, digest, read


def _key(path: Path) -> str:
    return uuid.uuid5(uuid.NAMESPACE_URL, "gradient-gym:preview:" + identity(path)).hex


def excerpt(answer: str) -> Row:
    """Limit bytes, dropping a split UTF-8 character rather than expanding it."""
    data = answer.encode()
    return {"text": data[:4096].decode(errors="ignore"), "truncated": len(data) > 4096}


def keep(path: Path, proof: str, answers: list[str]) -> None:
    """Save an independent cache only for a consented evaluation."""
    with cache.claim(path.parents[3], _key(path)) as folder:
        data = {
            "evaluation": identity(path),
            "proof": proof,
            "items": [excerpt(s) for s in answers],
        }
        cache.private_save(
            folder,
            "index.json",
            {"expires": time.time() + cache.TTL, "digest": digest(data)},
        )
        cache.private_save(folder, "previews.json", data)


def access(path: Path, proof: str, action: str, index: int) -> Row:
    """Return expiry only unless an explicit bounded reveal was requested."""
    with cache.claim(path.parents[3], _key(path)) as folder:
        file = component(folder, "previews.json")
        if action == "delete":
            file.unlink(missing_ok=True)
            return {}
        meta = cache.metadata(folder)
        if not file.exists() or meta.get("expires", 0) <= time.time():
            if action == "reveal":
                raise ValueError("Previews expired or deleted")
            return {}
        result = {"expires": meta["expires"]}
        if action == "reveal":
            if file.stat().st_mode & 0o077 or file.stat().st_size > 48 * 1024 * 1024:
                raise ValueError("Unsafe preview file")
            data = read(file)
            if (
                digest(data) != meta["digest"]
                or data["evaluation"] != identity(path)
                or data["proof"] != proof
                or not 0 <= index < len(data["items"])
            ):
                raise ValueError("Invalid preview")
            item = data["items"][index]
            result.update(text=item["text"], truncated=item["truncated"])
        return result
