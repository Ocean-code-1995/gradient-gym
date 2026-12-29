"""Read only verified local scores; course summaries cannot supply individual rows."""

from pathlib import Path

from gradient_gym.artifacts.layout import component
from gradient_gym.artifacts.serialization import Row
from gradient_gym.evaluation.comparison.paired import compare

from .evidence import verified_source


def observations(path: Path) -> list[Row]:
    """Validate all pairs before projecting any pages or exporting safe columns."""
    import pyarrow.parquet as pq

    folder, protocol, course = verified_source(path)
    if course:
        raise ValueError("Course summary only")
    rows = pq.ParquetFile(component(folder, "attempts.parquet")).read().to_pylist()
    compare(rows, protocol)
    result = []
    for row in rows:
        item = {
            k: row[k]
            for k in ("role", "task_id", "attempt", "passed", "total", "protocol")
        }
        item["score"] = row["passed"] / row["total"]
        if "seed" in protocol:
            item["seed"] = row["seed"]
        result.append(item)
    return sorted(result, key=lambda x: (x["task_id"], x["attempt"], x["role"]))


def attempt_page(rows: list[Row], task: int, offset: int) -> Row:
    """Pair attempts by index for inspection, not as separate sampling units."""
    selected = [r for r in rows if r["task_id"] == task]
    if not selected:
        raise ValueError("Unknown task")
    pairs = [
        {"attempt": a["attempt"], "base": a["score"], "sft": b["score"]}
        for a, b in zip(selected[::2], selected[1::2], strict=True)
    ]
    return {"task": task, "total": len(pairs), "rows": pairs[offset : offset + 25]}


def parquet_bytes(rows: list[Row]) -> bytes:
    """Encode only the validated projection without copying private file metadata."""
    import pyarrow as pa
    import pyarrow.parquet as pq

    sink = pa.BufferOutputStream()
    pq.write_table(pa.Table.from_pylist(rows), sink)
    return bytes(sink.getvalue())
