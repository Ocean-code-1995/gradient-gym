# PR 01 — Documentation and typing standards

**Awaiting acceptance · Implemented from `889e641`.** [Roadmap](../README.md#developer-experience--documentation--type-safety) · Next: [02 · ML domain documentation](02-ml-domain.plan.md)

## Problem and decision

At `e4006fe`, [DataPipeline](../../../src/gradient_gym/data/pipeline.py) says “Coordinate one active source. Loading again invalidates prior stages.” That explains an invariant without saying what the pipeline produces or who saves it. Adopt this review standard:

> A developer opening a significant module should understand its purpose, place in the application, inputs, outputs and guarantees without first reading its implementation.

| Level | Explain |
|---|---|
| Module | Why it exists, who consumes its output and where ownership ends. |
| Class | Responsibility, lifecycle, invariants and dependencies. Document constructor arguments once here. |
| Function or method | Behavior, meaningful parameters, result, side effects and actionable failures. |
| Inline comment | Why a non-obvious decision is necessary, not a translation of the code. |

Use an imperative summary for functions. Add a short context paragraph where the handoff matters. Use Google-style `Args:`, `Returns:` or `Yields:`, `Raises:` and `Attributes:` only where useful. Do not duplicate annotations or document `self`, `cls` or obvious `None` returns. Keep private helpers brief. Explain mathematical assumptions and units. Interfaces state obligations; implementations describe specific policies.

### Module example

Before: `"""Run-directory independent, staged MBPP preparation."""`

```python
"""Prepare training and evaluation data independently of experiment storage.

DataPipeline coordinates source loading, trace validation, grouped
splitting and method-specific preprocessing.

The resulting PreparedDataset contains the inputs required by training
and evaluation. Persistence is handled separately by pipeline.preparation.
"""
```

### Audit baseline

These are AST counts from the Evaluator branch, not a public API inventory or a quality score. Non-underscore names include nested callbacks, routes and validators.

| Scope | Snapshot |
|---|---|
| Production | 106 Python files, 279 functions/methods, 81 classes, 541 parameters excluding self/cls |
| Annotations | One missing parameter annotation and three missing returns |
| Documentation | 21 classes and 65 non-underscore functions missing docstrings; 172 non-underscore functions with one-line docs |
| Structure | No structured Google sections detected on those functions; 19 undocumented modules were package initializers |
| Precision | 99 signatures referenced Row, 30 referenced Any; counts may overlap |
| Tests | 173 functions/helpers, 290 of 300 parameters and 166 returns unannotated |

## Implementation checklist

- [x] Repeat the audit on merged main. Parse tracked Python with `ast`, including async, nested, positional-only, keyword-only and variadic parameters. Separate source, tests, CI scripts and skill tooling. Compare Ruff diagnostics separately; public visibility rules differ.
- [x] Inventory exported dashboard APIs and hooks. Record existing compiler settings and current check scope in [Makefile](../../../Makefile) and [pyproject.toml](../../../pyproject.toml).
- [x] Update [Python](../../../.agents/skills/python-engineering/SKILL.md), [architecture](../../../.agents/skills/repo-architecture/SKILL.md), [documentation](../../../.agents/skills/documentation-writing/SKILL.md) and [TypeScript](../../../.agents/skills/typescript/SKILL.md) guidance without duplicating rules. Keep a single owner for each rule.
- [x] Require production parameter and return annotations, including helpers, async generators and constructors. Prefer precise domain types; allow justified dynamic library boundaries. Preserve contextual TS inference.
- [x] Decide and record narrow exceptions for empty package markers, inherited contracts, framework callbacks, constructor docs and self-explanatory tests. Keep protocols documented at the point of definition.
- [x] Review one public API and one small helper per layer. Reject name repetition, filler, volatile internals, unnecessary abstractions and blanket rewrites. Do not gate CI or modify runtime code in this PR.

**Verify:** Compare the AST inventory with `uv run --no-sync ruff check --select D,ANN --statistics src tests scripts/ci` (diagnostic only; existing findings expected). Verify relative links. Manually inspect IDE hover for an existing class and ask whether the proposed text explains its consumer and limits.

## Merged-main verification · 889e641

Repeated the snapshot with Python AST over tracked `*.py` files. Count each function or async function definition, including nested helpers; include all argument kinds except `self` and `cls`. Count missing returns separately. For documentation, inspect names without a leading underscore, not just exported names. The earlier source and test totals above reproduced unchanged.

| Scope | Files | Functions | Missing parameters / total | Missing returns |
|---|---:|---:|---:|---:|
| src | 106 | 279 | 1 / 541 | 3 |
| tests | 21 | 173 | 290 / 300 | 166 |
| scripts/ci | 2 | 3 | 0 / 6 | 0 |
| .agents skill tooling | 1 | 4 | 0 / 6 | 0 |

[API middleware](../../../src/gradient_gym/api/app.py) lacks `call_next` and `gate` return types; the nested SSE generator needs an async iterator return. [Session.__init__](../../../src/gradient_gym/evaluation/sandbox.py) needs `-> None`. PR 04 owns those changes.

The diagnostic command above returned 746 findings: 292 missing argument annotations, 169 missing returns, 45 explicit Any diagnostics and 240 documentation findings. With `--config 'lint.pydocstyle.convention="google"'` it returned 743 (no D401). These are expected nonzero exits, not current gate failures. Ruff counts diagnostics, including individual uses of Any, not signatures. Its visibility rules and scopes differ from the AST scan; neither count measures explanation quality.

### Dashboard and existing checks

`rg '^export ' dashboard/src` found 45 declarations: 31 functions including one async, ten constants, three types and one class. [Transport](../../../dashboard/src/api/client.ts) exports schemas, inferred types, endpoint selection, HttpError and api. Hooks: useCatalog, useJobReview, useMonitor, usePending, useRun, useExperimentDraft and useExperimentSubmission. Review runKey, historySnapshot, reconcile, lossSeries, profileSummary, reserve and clear alongside their consumers. Document components only where behavior is non-obvious.

- `make check` runs Ruff lint and format checks on src/tests/scripts/ci, mypy on src and scripts/ci, pytest and offline lock verification. D and ANN are not selected. Mypy checks untyped bodies; stricter overrides cover config, schemas, splitting, training base/registry and provider contracts. Skill tooling is outside this gate.
- `make web` installs locked dependencies, tests and builds with TypeScript and Vite. [tsconfig](../../../dashboard/tsconfig.json) scopes strict mode, noUncheckedIndexedAccess and exactOptionalPropertyTypes to src. PR CI runs both targets on Python 3.13; 3.11–3.13 compatibility probes are not full test runs.

### Review samples and decisions

| Layer | Public contract to clarify | Small helper to keep concise |
|---|---|---|
| Data | DataPipeline returns prepared inputs without persistence | _check_source rejects replaced or mutated inputs |
| Training | SupervisedFineTuning.train returns saved artifact paths | _configure_sft builds options without allocating a model |
| Evaluation | MBPPEvaluator.evaluate yields observations, not a paired verdict | attempt_seed uses zero-based attempts and unsigned wraparound |
| Configuration | resolve_profile applies presets to new requests only | overrides preserves the flat receipt fields |
| Execution | probe distinguishes local verification from remote planning | check_placement rejects empty or misplaced models |
| Storage | ExperimentReader.verify checks persisted artifacts | bound interprets naive dates as UTC |
| Orchestration | run_real separates training-only and paired runs | _baseline checks reuse before spawning inference |
| CLI / API | main dispatches operations; build configures local access | resolve scopes an ID to a root; selected rejects unknown roots |
| Dashboard | useRun reconnects from cached history | reconcile distinguishes replay from required refresh |

Reviewed TypeScript language-service hover content for HttpError and endpoint (signatures only, no documentation) and Python signature/docstring output for DataPipeline. The class summary explains invalidation but omits its consumer; the proposed module example supplies that handoff. No graphical IDE inspection.

**PR 05 handoff:** Trial D107 only where construction is documented on the class, D104 only for confirmed empty markers and D103/D102 exceptions for self-explanatory tests. Use targeted suppressions only after confirming the contract. Review inherited methods and trivial callbacks individually; their parameter types are still required. Document protocol methods at definition. Google convention alone does not check imperative summaries. Keep those and architectural context in review; avoid global ANN401 exclusions.

**Checks:** Four skill folders passed quick_validate. `make check` passed (237 tests) and `make web` passed (17 tests, TypeScript and build). Existing Transformers deprecation and Vite chunk warnings remain. No source, CI, lint configuration or dependency changes.

## Handoff

For acceptance, compare the DataPipeline example with its current summary and review the PR 05 exception scope. After explicit acceptance, add the standards section to `docs/handbook/developer-experience.md` and link it from the [handbook index](../../handbook/README.md).
