"""Keep managed model downloads separate from read-only Hub snapshots."""

import re
import shutil
import uuid
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from gradient_gym.artifacts.layout import ROOT, component, discover, exclusive
from gradient_gym.artifacts.storage import Row, digest, read, save


class Request(BaseModel):
    """Scope all library operations to a Hub identity, never a filesystem path."""

    model_config = ConfigDict(extra="forbid", strict=True)
    name: str = Field(pattern=r"^[\w-]+/[\w.-]+$")
    revision: str = Field(default="main", pattern=r"^[\w.-]+$")
    action: Literal["inspect", "download", "hide", "restore", "preview", "delete"]
    confirmation: str = ""


def folder(root: Path, name: str, revision: str) -> Path:
    """Resolve the owned directory for exactly one commit."""
    return component(root, ".library/" + digest([name, revision]))


def source(name: str, revision: str, root: Path = ROOT) -> str:
    """Use verified managed downloads for local loads without changing identity."""
    dest = folder(root, name, revision)
    if component(dest, "receipt.json").is_file():
        item = read(dest / "receipt.json")
        if (item["name"], item["revision"]) != (name, revision):
            raise ValueError("Invalid model receipt")
        return str(component(dest, "weights"))
    return name


def listing(root: Path) -> list[Row]:
    """Merge managed revisions and shared cache references without fetching."""
    from huggingface_hub import scan_cache_dir
    from huggingface_hub.constants import HF_HUB_CACHE

    items: dict[str, Row] = {}
    if Path(HF_HUB_CACHE).is_dir():
        for repo in scan_cache_dir().repos:
            if repo.repo_type == "model":
                for rev in repo.revisions:
                    items[digest([repo.repo_id, rev.commit_hash])] = {
                        "name": repo.repo_id,
                        "revision": rev.commit_hash,
                        "size": rev.size_on_disk,
                        "managed": False,
                    }
    base = component(root, ".library")
    for p in base.glob("*/receipt.json"):
        data = read(component(base, str(p.relative_to(base))))
        if p.parent == folder(root, data["name"], data["revision"]):
            items[p.parent.name] = {**data, "managed": True}
    return [
        {**item, "hidden": component(base, key + ".hidden").exists()}
        for key, item in items.items()
    ]


def inspect_model(req: Request, root: Path) -> Row:
    """Preview public safe tensor files and bind the exact commit and byte count."""
    from huggingface_hub import HfApi

    info = HfApi(token=False).model_info(
        req.name, revision=req.revision, files_metadata=True
    )
    files = {
        s.rfilename: s.size
        for s in info.siblings or []
        if re.fullmatch(r"[\w.-]+\.(json|safetensors|txt|jinja|model)", s.rfilename)
    }
    if (
        not info.sha
        or "config.json" not in files
        or not any(k.endswith(".safetensors") for k in files)
        or any(v is None for v in files.values())
    ):
        raise ValueError("Expected public safetensors and complete size metadata")
    root.mkdir(parents=True, exist_ok=True)
    item = {
        "name": req.name,
        "revision": info.sha,
        "size": sum(int(v or 0) for v in files.values()),
    }
    return {
        **item,
        "confirmation": digest([item, files]),
        "free": shutil.disk_usage(root).free,
        "files": files,
    }


def download(root: Path, req: Request) -> Row:
    """Publish a complete isolated snapshot only after explicit preview."""
    from huggingface_hub import snapshot_download

    plan = inspect_model(req, root)
    if req.confirmation != plan["confirmation"] or plan["size"] > plan["free"]:
        raise ValueError("Review download again or free space")
    if any(
        (x["name"], x["revision"]) == (req.name, req.revision) for x in listing(root)
    ):
        raise ValueError("Already cached; restore the listing if hidden")
    dest = folder(root, req.name, req.revision)
    dest.mkdir(parents=True, exist_ok=False)
    try:
        weights = dest / "weights"
        snapshot_download(
            req.name,
            revision=req.revision,
            local_dir=weights,
            allow_patterns=list(plan["files"]),
            token=False,
        )
        for name, size in plan["files"].items():
            if component(weights, name).stat().st_size != size:
                raise ValueError("Incomplete download")
        save(dest / "receipt.json", {k: plan[k] for k in ("name", "revision", "size")})
    except Exception:
        shutil.rmtree(dest)
        raise
    return {"status": "Downloaded"}


def removal(root: Path, req: Request) -> Row:
    """Require a single-use preview and recheck references under the registry lock."""
    dest = folder(root, req.name, req.revision)
    item = read(component(dest, "receipt.json"))
    if (item["name"], item["revision"]) != (req.name, req.revision):
        raise ValueError("Invalid ownership")
    refs = []
    for job in discover(root):
        manifest = read(job / "manifest.json")
        if manifest["status"] in {"running", "queued", "pending"}:
            raise ValueError("Wait for active work before deleting")
        if (job / "request.json").exists():
            model = read(job / "request.json").get("recipe", {}).get("model", {})
            if model.get("name") == req.name:
                refs.append(manifest["run_id"])
    for kind in ("analyses", "selections"):
        for record in component(root, kind).glob("*.json"):
            entry = read(component(root, str(record.relative_to(root))))
            if entry.get("identity", entry).get("revision") == req.revision:
                refs.append(kind + "/" + record.stem)
    sizes = {}
    for p in dest.rglob("*"):
        if p.is_symlink() or (p.is_file() and p.stat().st_nlink != 1):
            raise ValueError("Shared or linked files are protected")
        if p.is_file():
            sizes[str(p.relative_to(dest))] = (p.stat().st_size, p.stat().st_mtime_ns)
    ticket = component(dest.parent, dest.name + ".ticket")
    state = digest([item, sorted(refs), sizes])
    if req.action == "preview":
        nonce = uuid.uuid4().hex
        save(ticket, {"state": state, "nonce": nonce})
        return {
            "size": sum(v[0] for v in sizes.values()),
            "references": refs,
            "confirmation": nonce,
        }
    consent = read(ticket)
    ticket.unlink()
    if not req.confirmation or consent != {"state": state, "nonce": req.confirmation}:
        raise ValueError("Storage changed; review again")
    before = shutil.disk_usage(root).free
    shutil.rmtree(dest)
    return {
        "status": "Deleted local weights",
        "size": max(0, shutil.disk_usage(root).free - before),
    }


def operate(root: Path, req: Request) -> Row:
    """Apply a reviewed library operation for CLI and dashboard callers."""
    if req.action == "inspect":
        return inspect_model(req, root)
    if not re.fullmatch("[a-f0-9]{40}", req.revision):
        raise ValueError("Pin a commit first")
    if req.action == "download":
        return download(root, req)
    with exclusive(root):
        if req.action in {"hide", "restore"}:
            path = component(
                root, ".library/" + digest([req.name, req.revision]) + ".hidden"
            )
            if req.action == "hide":
                save(path, {})
            else:
                path.unlink(missing_ok=True)
            return {"status": "Listing updated"}
        return removal(root, req)
