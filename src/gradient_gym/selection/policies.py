"""Canonical, replayable masks derived from one verified model inventory."""

import random
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from gradient_gym.artifacts.storage import Row, digest, read, save
from gradient_gym.model_analysis.spectrum import reopen

from .preview import preview, summary


class Policy(BaseModel):
    """A draft policy; only the fields belonging to its strategy may be supplied."""

    model_config = ConfigDict(extra="forbid", strict=True)
    strategy: Literal["full", "spectrum", "block_range", "random", "custom"]
    analysis_id: str = Field(pattern="^[a-f0-9]{64}$")
    top_percent: int = Field(default=25, ge=1, le=100)
    include_embeddings_and_head: bool = True
    start_block: int = Field(default=0, ge=0)
    end_block: int = Field(default=0, ge=0)
    module_families: list[str] = []
    seed: int = Field(default=42, ge=0)
    match_selection_id: str = ""
    based_on: str = ""
    include: list[str] = []
    exclude: list[str] = []


def stored(root: Path, key: str) -> Row:
    """Load an immutable selection by content ID, never an arbitrary path."""
    folder = root / "selections"
    path = folder / f"{key}.json"
    if (
        not re.fullmatch("[0-9a-f]{64}", key)
        or folder.is_symlink()
        or path.is_symlink()
    ):
        raise ValueError("Invalid selection ID")
    data: Row = read(path)
    if digest(data) != key:
        raise ValueError("Damaged selection")
    return data


def matched(rows: list[Row], target: set[str], seed: int) -> set[str]:
    """Sample a control without replacement, independently in each size stratum."""
    pools: dict[tuple[str, int], list[str]] = defaultdict(list)
    budget: Counter[tuple[str, int]] = Counter()
    fixed = set()
    for r in rows:
        if r["family"]:
            key = (r["family"], r["count"])
            pools[key].append(r["name"])
            if r["name"] in target:
                budget[key] += 1
        elif r["name"] in target:
            fixed.add(r["name"])
    rng = random.Random(seed)
    for k in sorted(budget):
        fixed.update(rng.sample(sorted(pools[k]), budget[k]))
    return fixed


def resolve(root: Path, p: Policy, persist: bool = False) -> Row:
    """Resolve checked edits against the original weights and optionally save."""
    scan = reopen(root, p.analysis_id)
    rows = scan["modules"]
    base = {"strategy", "analysis_id"}
    emb = {"include_embeddings_and_head"}
    allowed = {
        "full": set(),
        "spectrum": emb | {"top_percent"},
        "block_range": emb | {"start_block", "end_block", "module_families"},
        "random": {"seed", "match_selection_id"},
        "custom": {"based_on", "include", "exclude"} | (set() if p.based_on else emb),
    }
    if p.model_fields_set - base - allowed[p.strategy]:
        raise ValueError("Conflicting selection settings")
    eligible = {r["name"] for r in rows if r["family"]}
    names = {
        r["name"]
        for r in rows
        if p.include_embeddings_and_head
        and r["name"] in {"model.embed_tokens.weight", "lm_head.weight"}
    }
    parent = p.based_on or p.match_selection_id
    if parent:
        source = stored(root, parent)
        if source["policy"]["analysis_id"] != p.analysis_id:
            raise ValueError("Parent belongs to another analysis")
        names = set(source["names"])
    if p.strategy == "full":
        names = {r["name"] for r in rows}
    elif p.strategy == "spectrum":
        names = set(
            preview(scan, p.top_percent, p.include_embeddings_and_head)["names"]
        )
    elif p.strategy == "block_range":
        if (
            p.end_block < p.start_block
            or p.end_block > max(r["block"] for r in rows if r["family"])
            or not set(p.module_families) <= {r["family"] for r in rows}
        ):
            raise ValueError("Invalid block range or families")
        names.update(
            r["name"]
            for r in rows
            if r["family"] in p.module_families
            and p.start_block <= r["block"] <= p.end_block
        )
    elif p.strategy == "random":
        if not parent:
            raise ValueError("Select a saved control target")
        names = matched(rows, names, p.seed)
    else:
        if (
            not set(p.include) <= eligible - names
            or not set(p.exclude) <= eligible & names
        ):
            raise ValueError("Unknown, overlapping or redundant override")
        names = (names | set(p.include)) - set(p.exclude)
    if not names & eligible:
        raise ValueError("Select at least one projection")
    result = summary(scan, sorted(names))
    result.update(
        policy=p.model_dump(include=base | allowed[p.strategy]),
        model=scan["identity"]["model"],
        revision=scan["identity"]["revision"],
        shapes={r["name"]: r["shape"] for r in rows if r["name"] in names},
    )
    key = digest(result)
    if persist:
        if (root / "selections").is_symlink():
            raise ValueError("Unsafe selection folder")
        save(root / "selections" / f"{key}.json", result)
    return {**result, "id": key}
