"""Resolve a per-family cutoff without changing the source analysis."""

from gradient_gym.artifacts.storage import Row, digest


def preview(scan: Row, percent: int, embeddings: bool) -> Row:
    """Count distinct parameter tensors rather than aliases or block percentages."""
    if not 1 <= percent <= 100:
        raise ValueError("Choose 1–100 percent")
    rows = scan["modules"]
    names = []
    for row in rows:
        family = row["family"]
        if family:
            size = sum(r["family"] == family for r in rows)
            if row["rank"] <= size * percent // 100:
                names.append(row["name"])
        elif embeddings and row["name"] in {
            "lm_head.weight",
            "model.embed_tokens.weight",
        }:
            names.append(row["name"])
    return summary(scan, names)


def summary(scan: Row, names: list[str]) -> Row:
    """Report the actual mask and its immutable identity."""
    rows = scan["modules"]
    chosen = [r for r in rows if r["name"] in names]
    return {
        "names": sorted(names),
        "trainable": sum(r["count"] for r in chosen),
        "total": sum(r["count"] for r in rows),
        "mask": digest([scan["identity"]["inventory"], sorted(names)]),
    }
