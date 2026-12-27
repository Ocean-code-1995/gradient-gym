# PR 04 — Type precision and test quality

**Awaiting acceptance · Implemented from `68a5696`.** [Roadmap](../README.md#developer-experience--documentation--type-safety) · Depends on [03 · Application and infrastructure documentation](03-application-infrastructure.plan.md) · Next: [05 · Frontend and automated enforcement](05-frontend-enforcement.plan.md)

## Problem and example

`Row = dict[str, Any]` in [serialization](../../../src/gradient_gym/artifacts/serialization.py) is useful for generic JSON, but `log_evaluation(self, evaluation: Row) -> str` hides the required keys from callers. Prefer precise types where a stable shape crosses modules.

```python
class EvaluationPayload(TypedDict):
    """Paired evaluation inputs required to publish an evaluation."""

    protocol: Row
    attempts: list[Row]


def log_evaluation(self, evaluation: EvaluationPayload) -> str:
    ...
```

The shipped envelope requires both keys. Historical and current protocols differ, so the comparison layer retains responsibility for validating the nested rows at runtime.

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

- [x] Repeat PR 01 counts on current main. Inspect positional-only, keyword-only, variadic, nested, callback, async and special methods. Exempt implicit `self` and `cls`. Annotate every production parameter and return, including private helpers.
- [x] Start with [API middleware and SSE](../../../src/gradient_gym/api/app.py): type `call_next` using the installed framework contract, `gate` with the response type and `generate` with `AsyncIterator[str]`. Add `-> None` to [Session.__init__](../../../src/gradient_gym/evaluation/sandbox.py). Confirm annotations do not alter FastAPI schemas.
- [x] Rank broad contracts by number of consumers and failure risk. Trace writer, reader, evaluation and provider boundaries. Tighten stable shapes first; retain generic storage and genuinely dynamic PyTorch/Transformers values. Record exceptions and avoid new runtime imports of optional ML libraries.
- [x] Annotate fixtures, mock callbacks, parametrized tests, helper functions, generators and test returns. Use concrete fixture values and pytest types. Review CI scripts separately. Do not pad coverage with `Any`, unchecked casts or blanket ignores.
- [x] Check historical JSON/Parquet replay, CLI/API parity, lazy imports, worker packaging and old receipt compatibility. Do not change persisted shapes, defaults or acceptance behavior. Flag further evaluation fingerprint changes.
- [x] Run `make check`, then `uv run --no-sync mypy tests --follow-imports=silent` as a diagnostic outside the current gate. Record independent production/test deltas and unresolved third-party typing issues for PR 05.

**Manual acceptance:** Check IDE completions for a narrowed payload and verify that omitting a required field fails a temporary static check. Confirm that a valid historical fixture still loads and no optional model dependency is imported at startup.

**Decision:** Prioritize the two writer entry points that share the same required keys. Reader tables and provider capabilities already have typed interfaces. Leave versioned manifest and receipt JSON, SDK payloads and dynamically loaded model objects at their existing boundaries.

## Handoff

Verified `cf825bb` against `68a5696`:

- AST audit (all argument kinds except implicit receivers): production 279 functions, 541 parameters, missing parameters/returns 1/3 → 0/0. Tests 173 functions, 300 → 308 parameters, missing 290/166 → 0/0. CI helpers (3 functions) and skill tooling (4) already complete.
- `make check` passed: 237 tests including historical replay, prior receipts, provider doubles and archive imports, plus Ruff, production mypy and lock check. Four Transformers deprecation warnings. `make web`: 17 tests and build passed with bundle-size warning.
- `uv run --no-sync mypy tests --follow-imports=silent`: 21 errors → 0. For PR 05 use `MYPYPATH=src uv run --no-sync mypy --no-incremental tests --follow-imports=silent --disallow-untyped-defs --warn-unused-ignores` (passed). Without the source path, isolated checks can silently resolve the editable package as Any. Six line-specific arg-type exceptions cover four intentionally invalid calls and two lightweight TRL doubles; no outstanding diagnostic.
- OpenAPI and captured CLI help unchanged. CLI and artifact imports did not load torch, TRL, datasets or Transformers. Source-aware mypy revealed the attempts list type and rejected a missing attempts key. Editor completion remains a manual acceptance step: import EvaluationPayload from gradient_gym.artifacts and check the two suggested dictionary keys.
- Sandbox annotations change the evaluation source fingerprint. Generate a fresh baseline for new comparisons and review remote quotes again after worker source changes. No paid jobs, live GPUs or saved artifact migrations.

After explicit acceptance, add the typing and tests section to `docs/handbook/developer-experience.md` and link it from the [handbook index](../../handbook/README.md).
