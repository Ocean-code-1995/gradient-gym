# PR 04 — Type precision and test quality

**Draft · Direction agreed; implementation pending approval.** [Roadmap](../README.md#developer-experience--documentation--type-safety) · Depends on [03 · Application and infrastructure documentation](03-application-infrastructure.plan.md) · Next: [05 · Frontend and automated enforcement](05-frontend-enforcement.plan.md)

## Problem and example

`Row = dict[str, Any]` in [serialization](../../../src/gradient_gym/artifacts/serialization.py) is useful for generic JSON, but `log_evaluation(self, evaluation: Row) -> str` hides the required keys from callers. Prefer precise types where a stable shape crosses modules.

```python
class EvaluationPayload(TypedDict):
    """Paired evaluation inputs required to publish an evaluation."""

    protocol: EvaluationProtocol
    attempts: list[AttemptRecord]


def log_evaluation(self, evaluation: EvaluationPayload) -> str:
    ...
```

This is a candidate, not a shipped API. Derive `EvaluationProtocol` and `AttemptRecord` from real callers, including historical fixtures. Do not require fields absent from legitimate old records. Check dictionary invariance and avoid casts or copies just to satisfy mypy. A `TypedDict` does not validate untrusted JSON at runtime.

| Situation | Prefer |
|---|---|
| External config and API contracts | Strict Pydantic models at validated boundaries |
| Internal structured result | Frozen dataclass |
| Stable dictionary | `TypedDict` with required and optional keys |
| Interchangeable behavior | `Protocol` |
| Fixed string choices | `Literal` |
| Read-only collections | `Sequence[T]` or `Mapping[K, V]` |
| Streaming | `Iterator[T]` or `AsyncIterator[T]` |
| Filesystem paths | `Path` |
| Dynamic SDK objects | Narrow supported types where practical; otherwise justified `Any` |

## Examples for tests

```python
def test_reject_modified_source(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Ensure modified traces cannot bypass a previous validation."""
    ...


def test_reject_empty_validation_split() -> None:
    ...
```

These illustrate style, not new tests to copy. Use only required fixtures. An empty validation split is valid for training-only development; name the rejecting scenario explicitly, e.g. `test_quick_rejects_empty_validation_split`. Explain non-obvious invariants in complex integration, statistical and fixture code; descriptive test names suffice otherwise.

## Implementation checklist

- [ ] Repeat PR 01 counts on current main. Inspect positional-only, keyword-only, variadic, nested, callback, async and special methods. Exempt implicit `self` and `cls`. Annotate every production parameter and return, including private helpers.
- [ ] Start with [API middleware and SSE](../../../src/gradient_gym/api/app.py): type `call_next` using the installed framework contract, `gate` with the response type and `generate` with `AsyncIterator[str]`. Add `-> None` to [Session.__init__](../../../src/gradient_gym/evaluation/sandbox.py). Confirm annotations do not alter FastAPI schemas.
- [ ] Rank broad contracts by number of consumers and failure risk. Trace writer, reader, evaluation and provider boundaries. Tighten stable shapes first; retain generic storage and genuinely dynamic PyTorch/Transformers values. Record exceptions and avoid new runtime imports of optional ML libraries.
- [ ] Annotate fixtures, mock callbacks, parametrized tests, helper functions, generators and test returns. Use concrete fixture values and pytest types. Review CI scripts separately. Do not pad coverage with `Any`, unchecked casts or blanket ignores.
- [ ] Check historical JSON/Parquet replay, CLI/API parity, lazy imports, worker packaging and old receipt compatibility. Do not change persisted shapes, defaults or acceptance behavior. Flag further evaluation fingerprint changes.
- [ ] Run `make check`, then `uv run --no-sync mypy tests --follow-imports=silent` as a diagnostic outside the current gate. Record independent production/test deltas and unresolved third-party typing issues for PR 05.

**Manual acceptance:** Check IDE completions for a narrowed payload and verify that omitting a required field fails a temporary static check. Confirm that a valid historical fixture still loads and no optional model dependency is imported at startup.

**Open decision:** Prefer a smaller useful typed boundary over a universal evaluation schema if historical and current payloads differ. Do not redesign storage in this PR.

## Handoff

Record the verified revision, commands, results, exceptions and limitations here before requesting acceptance. No implementation checks have run for this plan yet. After explicit acceptance, add the typing and tests section to `docs/handbook/developer-experience.md` and link it from the [handbook index](../../handbook/README.md).
