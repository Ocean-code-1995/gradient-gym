# 1.2.16 · PR 03 — Explain failed answers without changing scores

**Awaiting acceptance · implemented offline · third of three.** [Roadmap](../README.md#checkpoint-1216--experiment-reliability) · [Architecture](../../architecture.md#experiment-reliability)

## Problem and outcome

Before: 0/3 can mean invalid Python, an exception, a timeout or three incorrect outputs. The old Quick result cannot establish which occurred. After: compare failure counts by model and drill into one paired attempt. Optional private answer inspection is separate from [PR 01 recovery](01-evaluation-resilience.plan.md). PR 02 training measurements are not evaluation evidence.

Scope: Standard MBPP single-turn only. Preserve the current extraction rule, test order, partial credit, paired bootstrap and existing plots. No rescoring old runs by default, generated-code execution in the browser, public answer export or course protocol change.

## Wireframes (illustrative)

```text
Evaluation › Review
[ ] Keep private answer previews locally for 24 hours
    Off by default. Temporary recovery data is not an inspection archive.

Results › Failure breakdown                         [All outcomes ▾]
Outcome              Reference     Candidate       per attempt
All tests passed       5 / 8         6 / 8
Incorrect tests        2 / 8         1 / 8
Syntax error           1 / 8         1 / 8          [Inspect]
Task 15 · Attempt 1    2 / 3         3 / 3          [Details ▸]
Reference: incorrect tests     Candidate: passed
Answer previews not retained.                      [Protocol ▸]

Opted in only: [Reveal plain text]  Expires 09:42 UTC  [Delete previews…]
```

Keep the attempted-generation denominator distinct from task count and mean test fraction. Provide text counts, labeled filters, keyboard expand/collapse and stacked narrow-screen rows.

## Proposed files and ownership

```text
src/gradient_gym/
  evaluation/{sandbox,diagnostics}.py   safe execution result and classification
  pipeline/benchmark_scoring.py         attempt-level handoff, existing score
  artifacts/diagnostics.py              private previews and sealed sidecar
  pipeline/{observations,evidence}.py    verify and join optional evidence
  api/jobs.py · cli/jobs.py              retention choice and scoped reads
dashboard/src/features/evaluation/
  workspace/Review.tsx                  explicit opt-in
  {Analysis,Observations,FailureBreakdown}.tsx
  evidenceSchema.ts                     optional versioned evidence
tests/                                   synthetic answer/error fixtures
```

## Contract and implementation checklist

- [ ] Capture bounded structured reason codes inside the existing isolated execution path, never exception strings, stdout, test contents or arbitrary traces. Preserve code extraction, scored tests including the shown example, timeout semantics and attempt seeds. Never rerun untrusted code to diagnose it.
- [ ] Assign one primary outcome: passed, format failure (explicit unsupported wrapper/empty answer that failed), syntax error, runtime exception, timeout, incorrect tests, or unknown. Recognized fenced Python remains valid. Record failed phase and passed/total independently. Explicit timeouts outrank other answer failures; use the first observed remaining failure, distinguishing assertion mismatches from runtime exceptions. Never infer a cause from zero alone.
- [ ] Treat missing image, dead sandbox, invalid setup, corrupt receipt or scoring interruption as infrastructure failures, not model zeroes. Route to PR 01; do not publish partial comparisons. Test ambiguous cases explicitly.
- [ ] Seal an optional versioned diagnostics sidecar keyed by evaluation, protocol digest, role, task, attempt and seed. Validate uniqueness, join coverage and counts against canonical attempts. Preserve score columns, task aggregation, bootstrap and classification. Include scorer dependencies in protocol fingerprints; disallow silent reuse across incompatible versions. Missing legacy/reused diagnostics show unavailable, never zero or invented categories.
- [ ] Add a separate reviewed, default-off preview policy; keep `artifacts.save.raw_predictions` false. Store bounded plain-text previews outside portable artifacts, owner-only under the selected root. Bind consent to the reviewed attempt, not the underlying model. Never unlock recovery bytes via the UI. No preview on reuse without authorization. Require explicit reveal, authorize each read, disable caching, escape all text and show truncation. Expire after 24 hours or delete earlier; no content in logs, telemetry, summaries or exports.
- [ ] Render model-aware breakdown, matched task drill-down and empty/expired states. Keep the same canonical numerical results for local, remote and recovered runs.

## Verification and manual acceptance

Local verification: make check (331 tests) and make web (including plain-text reveal and build) passed. Manual acceptance remains open; no provider, real model or paid run used. Checklists remain the acceptance criteria.

- [ ] Offline: exercise each outcome including mixed failures and partial passes, missing diagnostics, duplicate joins, hostile HTML, oversized output, wrong root, expired/deleted previews and infrastructure interruption. Compare scores and paired statistics with and without diagnostics. Run `make check` and `make web`.
- [ ] Manual: replay a synthetic eight-task comparison; reconcile totals and inspect a partial answer. Verify old results still render. Test opt-out, reveal, expiry and deletion with harmless text; confirm no scripts run or private data appears in exports.

**Decision:** explicit opt-in, 24-hour local retention, 4 KiB per preview. Keep retry data separate. After acceptance extend [MBPP how-to](../../handbook/mbpp-sft.md) with classifications, privacy controls and interpretation.
