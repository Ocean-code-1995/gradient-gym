"""Offline receipt boundaries, independent of the current Quick preset."""

from pathlib import Path

import pytest

from gradient_gym.artifacts.storage import Row
from gradient_gym.execution.contracts import ReceiptError, validate_receipt


@pytest.fixture
def receipt() -> tuple[Row, Row]:
    profile = {
        "version": 1,
        "profile": "quick",
        "train_groups": 16,
        "validation_groups": 8,
        "max_steps": 10,
        "eval_steps": 2,
        "attempts": 1,
    }
    plan = {
        "key": "job",
        "profile": "quick",
        "stage": "training",
        "receipt_version": 1,
        "effective": profile,
    }
    events = [
        dict(
            version=1,
            run_id="job",
            stage="training",
            id=i,
            time="now",
            step=i,
            loss=0.0,
            **({"eval_loss": 0.0} if not i % 2 else {}),
        )
        for i in range(1, 11)
    ]
    perf = {"seconds": 1, "parameters": 1, "steps": 10, "weight_update": True}
    data = {
        "version": 1,
        "key": "job",
        "stage": "training",
        "effective": profile.copy(),
        "events": events,
        "metadata": {"training/performance.json": perf},
        "files": {},
        "revision": "abc",
        "probe": {"Verified placement": "cuda"},
    }
    return plan, data


def test_baseline_contract(receipt: tuple[Row, Row]) -> None:
    plan, data = receipt
    plan["effective"]["version"] = data["effective"]["version"] = 2
    with pytest.raises(ReceiptError, match="Validation"):
        validate_receipt(plan, data)
    rows = data["events"]
    row = {**rows[0], "step": 0, "eval_loss": 0.0}
    del row["loss"]
    rows.insert(0, row)
    for i, event in enumerate(rows, 1):
        event["id"] = i
    validate_receipt(plan, data)
    rows.append({**row, "id": 12})
    with pytest.raises(ReceiptError):
        validate_receipt(plan, data)


@pytest.mark.parametrize(
    "patch",
    [
        {"loss": None},
        {"eval_loss": None},
        {"loss": float("nan")},
        {"eval_loss": float("inf")},
        {"loss": "0"},
        {"step": 3},
        {"stage": "probe"},
    ],
)
def test_invalid_metric(receipt: tuple[Row, Row], patch: Row) -> None:
    plan, data = receipt
    data["events"][1].update(patch)
    with pytest.raises(ValueError):
        validate_receipt(plan, data)


@pytest.mark.parametrize(
    "case",
    [
        "missing",
        "extra",
        "off-cadence",
        "performance",
        "profile",
        "version",
        "stage",
        "duplicate",
    ],
)
def test_invalid_schedule(receipt: tuple[Row, Row], case: str) -> None:
    plan, data = receipt
    validate_receipt(plan, data)
    events = data["events"]
    if case == "missing":
        del events[1]["eval_loss"]
    elif case == "extra":
        events.append(dict(events[0], id=11, step=11))
    elif case == "duplicate":
        events.append(events[-1])
    elif case == "off-cadence":
        events[0]["eval_loss"] = events[1].pop("eval_loss")
    elif case == "performance":
        data["metadata"]["training/performance.json"]["steps"] = 9
    elif case == "profile":
        data["effective"]["attempts"] = 2
    elif case == "stage":
        data["stage"] = "probe"
    else:
        data["version"] = 2
    with pytest.raises(ReceiptError):
        validate_receipt(plan, data)


def test_original_contract_only(receipt: tuple[Row, Row]) -> None:
    plan, data = receipt
    for key in ("version", "stage", "effective"):
        del data[key]
    del plan["receipt_version"], plan["effective"]
    plan.update(
        bundle_files=Path("tests/fixtures/legacy-bundle-f9a3856.txt")
        .read_text()
        .splitlines(),
        training_groups=385,
        course_sha="f252460c40be0232f70cbb84737aa8d7066d2ccc63fbae640cf001beab63d403",
    )
    validate_receipt(plan, data)
    assert "version" not in data and "effective" not in plan
    plan["bundle_files"].pop()
    with pytest.raises(ReceiptError, match="inspect"):
        validate_receipt(plan, data)
