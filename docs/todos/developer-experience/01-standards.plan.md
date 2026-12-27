# PR 01 — Documentation and typing standards

**Draft · Direction agreed; implementation pending approval.** [Roadmap](../README.md#developer-experience--documentation--type-safety) · Next: [02 · ML domain documentation](02-ml-domain.plan.md)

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

- [ ] Repeat the audit on merged main. Parse tracked Python with `ast`, including async, nested, positional-only, keyword-only and variadic parameters. Separate source, tests, CI scripts and skill tooling. Compare Ruff diagnostics separately; public visibility rules differ.
- [ ] Inventory exported dashboard APIs and hooks. Record existing compiler settings and current check scope in [Makefile](../../../Makefile) and [pyproject.toml](../../../pyproject.toml).
- [ ] Update [Python](../../../.agents/skills/python-engineering/SKILL.md), [architecture](../../../.agents/skills/repo-architecture/SKILL.md), [documentation](../../../.agents/skills/documentation-writing/SKILL.md) and [TypeScript](../../../.agents/skills/typescript/SKILL.md) guidance without duplicating rules. Keep a single owner for each rule.
- [ ] Require production parameter and return annotations, including helpers, async generators and constructors. Prefer precise domain types; allow justified dynamic library boundaries. Preserve contextual TS inference.
- [ ] Decide and record narrow exceptions for empty package markers, inherited contracts, framework callbacks, constructor docs and self-explanatory tests. Keep protocols documented at the point of definition.
- [ ] Review one public API and one small helper per layer. Reject name repetition, filler, volatile internals, unnecessary abstractions and blanket rewrites. Do not gate CI or modify runtime code in this PR.

**Verify:** Compare the AST inventory with `uv run --no-sync ruff check --select D,ANN --statistics src tests scripts/ci` (diagnostic only; existing findings expected). Verify relative links. Manually inspect IDE hover for an existing class and ask whether the proposed text explains its consumer and limits.

**Open decision:** Which exceptions can be expressed narrowly by Ruff? Hand unresolved cases to PR 05 with examples, not blanket exclusions.

## Handoff

Record the verified revision, commands, results, exceptions and limitations here before requesting acceptance. No implementation checks have run for this plan yet. After explicit acceptance, add the standards section to `docs/handbook/developer-experience.md` and link it from the [handbook index](../../handbook/README.md).
