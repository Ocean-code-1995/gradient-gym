# 1.2.15 · PR 03 — Guided evaluation workspace

**Implemented · manual acceptance pending**. [Roadmap](../README.md#checkpoint-1215--unified-evaluation) · [Architecture](../../architecture.md#unified-evaluation) · Depends on PR 02.

## Outcome

Today a successful custom Spectrum run has no course evaluation action. After this series, compare its pinned Qwen3-0.6B checkpoint with the matching base without retraining. Allow independent model choices and reverse direction. Keep official 1.7B scoring separate. This PR owns guided evaluation workspace. No new training methods, certificate claims or paid acceptance jobs.

## Illustrative flow and wireframe

```text
Evaluation    1 Models → 2 Benchmark → 3 Compute → 4 Review
[Search reference]  [Swap] [Search candidate]   Matched / Exploratory / Blocked
MBPP  (•) Standard  ( ) Fundamentals · reason when disabled
[Quick] [Full]   Tasks × attempts × models   [Advanced generation] [Statistics]
[Local GPU] [Hugging Face Jobs]   GPU ▾  Timeout  Budget   [Reuse reference]
Review · pinned models · rate · exposure, not cap   [Confirm paid evaluation]
```

## Proposed file ownership

dashboard/src/features/evaluation/workspace/ · features/compute/ · api/client.ts

## Implementation and acceptance

- [x] Build a keyboard-accessible, responsive stepper with shared searchable model cards and independent defaults. Show reasons and clear invalid reviews after edits or swaps.
- [x] Show frozen protocol settings, attempt count and reuse eligibility. Keep generation configuration versioned. Use existing hardware catalog, approval and recovery controls.
- [ ] Test stale responses, missing inputs, disabled course scoring and explicit confirmation. Manually inspect both themes and narrow layouts; stop at review.
- [ ] Run make check and make web offline; record limitations separately. Manual acceptance: follow the example above with fixtures, verify the shown outcome and no paid dispatch.

Offline coverage: tests/integration/test_benchmark.py, tests/unit/test_benchmark_models.py and dashboard evaluation tests. Manual acceptance remains open; no live inference or provider acceptance claimed. See the [dashboard guide](../../handbook/mbpp-sft.md).
