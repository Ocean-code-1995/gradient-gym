"""Project committed events into the same sparse table live and on disk."""

import pyarrow as pa

from .serialization import Row

_METRIC_SCHEMA = pa.schema(
    [
        ("run_id", pa.string()),
        ("id", pa.int64()),
        ("attempt", pa.string()),
        ("time", pa.string()),
        ("stage", pa.string()),
        ("step", pa.int64()),
        ("loss", pa.float64()),
        ("learning_rate", pa.float64()),
        ("grad_norm", pa.float64()),
        ("clip_limit", pa.float64()),
        ("above_limit", pa.float64()),
        ("gradient_norm", pa.float64()),
        ("epoch", pa.float64()),
        ("train_samples_per_second", pa.float64()),
    ],
    metadata={"schema_version": "1.0"},
)


def metric_table(events: list[Row]) -> pa.Table:
    """Keep cursor order and project both losses when one event reports both.

    The schema selects metric fields without inferring types from sparse values.
    Attempt identifiers are stored as text, including numeric import IDs.
    A validation point shares the event ID but has its own stage and loss.
    """
    points = []
    for event in events:
        if "step" not in event:
            continue
        point = event
        if event.get("attempt") is not None and not isinstance(event["attempt"], str):
            point = dict(event, attempt=str(event["attempt"]))
        if "eval_loss" in point:
            points.append(dict(point, loss=point["eval_loss"], stage="validation"))
        if "loss" in point or "eval_loss" not in point:
            points.append(point)
    return pa.Table.from_pylist(points, schema=_METRIC_SCHEMA)
