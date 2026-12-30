"""Resolve adapter shapes without creating model parameters."""

from gradient_gym.artifacts.storage import Row, digest
from gradient_gym.config.models.lora import LoRA


def resolve(model: str, revision: str, rows: list[Row], policy: LoRA) -> Row:
    """Bind canonical adapter paths and added parameter counts to the pinned inventory."""
    modules = {
        row["name"].removesuffix(".weight"): row for row in rows if row["family"]
    }
    targets = policy.targets
    paths = set(targets.paths or [])
    if targets.families:
        blocks = (
            {row["block"] for row in modules.values()}
            if targets.blocks == "all"
            else set(targets.blocks)
        )
        paths = {
            name
            for name, row in modules.items()
            if row["block"] in blocks and row["family"] in targets.families
        }
        if len(paths) != len(blocks) * len(targets.families):
            raise ValueError("Missing LoRA projection family or block")
    if not paths or not paths <= modules.keys():
        raise ValueError(
            "Select eligible LoRA projection paths from the pinned inventory"
        )
    shapes = {}
    for name in sorted(paths):
        row = modules[name]
        if (
            row.get("aliases")
            or len(row["shape"]) != 2
            or min(row["shape"]) < policy.rank
        ):
            raise ValueError(f"Unsupported target or excessive LoRA rank for {name}")
        shapes[name] = row["shape"]
    base = sum(row["count"] for row in rows)
    count = policy.rank * sum(sum(shape) for shape in shapes.values())
    identity = {
        "version": 1,
        "model": model,
        "revision": revision,
        "shapes": shapes,
        "total": base,
        "trainable": count,
        "inventory": digest(sorted((row["name"], row["shape"]) for row in rows)),
        **policy.model_dump(exclude={"targets", "fingerprint"}),
    }
    fingerprint = digest(identity)
    if policy.fingerprint and policy.fingerprint != fingerprint:
        raise ValueError("LoRA selection changed; review the adapter again")
    return {
        **identity,
        "fingerprint": fingerprint,
        "modules": list(modules.values()),
        "bf16_bytes": count * 2,
    }
