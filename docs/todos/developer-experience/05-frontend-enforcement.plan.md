# PR 05 — Frontend and automated enforcement

**Draft · Direction agreed; implementation pending approval.** [Roadmap](../README.md#developer-experience--documentation--type-safety) · Depends on [04 · Type precision and test quality](04-type-precision-tests.plan.md)

## Problem and examples

Strict TypeScript catches many mismatches, but it cannot explain why a chart must preserve two observations at one step. Add TSDoc where public behavior or lifecycle is not obvious. Preserve inference for local callbacks and simple components.

Illustrative event-merging contract, not a request for a new helper:

```typescript
/**
 * Reconcile persisted training history with incoming live events.
 *
 * Event identity is based on the run and event ID rather than the
 * training step, because training and validation metrics may share
 * the same step.
 *
 * @param history - Previously recorded events.
 * @param incoming - Newly received events.
 * @returns Deduplicated events in execution order.
 */
```

Apply the actual contract to [lossSeries](../../../dashboard/src/charts/lossSeries.ts), which does not deduplicate:

```typescript
/**
 * Project recorded training events into separate chart series.
 *
 * @param events - Run events in journal order.
 * @returns Training and validation points, retaining zero values and
 * separate measurements at the same step. Missing values stay absent.
 */
```

### Proposed Ruff configuration

Merge with [existing settings](../../../pyproject.toml), not a second TOML table. Trial configuration only:

```toml
[tool.ruff.lint]
extend-select = [
    "D",
    "ANN001",
    "ANN002",
    "ANN003",
    "ANN201",
    "ANN202",
    "ANN204",
]

[tool.ruff.lint.pydocstyle]
convention = "google"
```

Check `ANN205` and `ANN206` for class and static methods too. Use narrow exceptions for constructor documentation already on the class, genuinely empty package markers and test docstrings. Preserve test annotation checks. Do not broadly silence dynamic-type diagnostics or exempt every initializer.

## Implementation checklist

- [ ] Review [API client](../../../dashboard/src/api/client.ts), shared schemas, exported hooks, charts and non-obvious components. Describe runtime validation, cache invalidation, stale responses, cancellation, event ordering and reconnect cursors where applicable. Skip boilerplate for trivial UI.
- [ ] Keep [strict compiler settings](../../../dashboard/tsconfig.json), including `noUncheckedIndexedAccess` and `exactOptionalPropertyTypes`. Keep external data unknown until validated. Annotate public contracts when useful without duplicating Zod types or adding casts.
- [ ] Compare Ruff diagnostics against PR 01 and PR 04. Enable Google-style presence/format rules and annotation checks incrementally. Document every scoped exception and verify private helpers and nested callbacks not covered by lint through review.
- [ ] Tighten mypy for verified modules while retaining current strict overrides. Check staged changes against Python 3.11–3.13 support. Keep tests in a separate type-check scope until verified. Avoid adding dependencies without a demonstrated gap.
- [ ] Confirm `make check` runs Python checks and `make web` separately runs dashboard tests, `tsc --noEmit` and production build. Confirm both run in PR CI. Do not assume the Python-only hook builds the dashboard.
- [ ] Run negative probes on disposable copies: remove a required docstring, parameter annotation and return type; introduce an incompatible Python assignment and a TS error. Confirm intended failures and actionable locations. Remove probes and rerun both targets.
- [ ] Compare final counts to PR 01, record remaining exceptions and sample IDE hover output. Inspect documentation meaning manually; lint cannot establish architectural accuracy.

**Manual acceptance:** A reviewer can explain the difference between zero and missing loss, identify the owner of reconnection and understand a provider interface from hover text. A trivial callback remains readable. No UI redesign, event changes or new training behavior.

**Open decision:** If a rule conflicts with legitimate framework signatures, choose the smallest defensible exception. Keep unsupported rules advisory with a recorded reason rather than disabling an entire rule family.

## Handoff

Record the verified revision, commands, results, exceptions and limitations here before requesting acceptance. No implementation checks have run for this plan yet. After explicit acceptance, add the frontend and enforcement section to `docs/handbook/developer-experience.md` and link it from the [handbook index](../../handbook/README.md).
