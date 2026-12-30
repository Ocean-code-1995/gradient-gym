# 1.2.15 · PR 01 — Model contracts and independent reference and candidate selection

**Implemented · manual acceptance pending**. [Roadmap](../README.md#checkpoint-1215--unified-evaluation) · [Architecture](../../architecture.md#unified-evaluation) · First change.

## Outcome

Today a successful custom Spectrum run has no course evaluation action. After this series, compare its pinned Qwen3-0.6B checkpoint with the matching base without retraining. Allow independent model choices and reverse direction. Keep official 1.7B scoring separate. This PR owns model contracts and independent reference and candidate selection. No new training methods, certificate claims or paid acceptance jobs.

## Illustrative flow and wireframe

```text
[Reference ▾]                        ⇄  [Candidate ▾]
Qwen3-0.6B · Original base              Qwen3-0.6B · SFT · Spectrum 25%
596M parameters · c1899de2              Seed 42 · 265.7M trained (44.6%) · 81257c86
Matched lineage · individual tokenizers checked at load
Search [name or ID] → Base models / Trained checkpoints / Enter Hub ID
```

## Proposed file ownership

pipeline/benchmark_models.py · api/jobs.py · tests/unit/test_benchmark_models.py

## Implementation and acceptance

- [x] Resolve local checkpoints, private Hub runs and public Qwen3 models on either side. Pin revisions; never execute repository code. Reject same weights, missing or incompatible inputs.
- [x] Show group, run label, date, short ID and actual training counts when known. Treat unverified ancestry or different bases as exploratory. Never infer a training effect from different bases.
- [x] Test model-first identity, swaps, missing provenance and course restriction. Inspect the 0.6B Spectrum fixture without a network call.
- [ ] Run make check and make web offline; record limitations separately. Manual acceptance: follow the example above with fixtures, verify the shown outcome and no paid dispatch.

Offline coverage: tests/integration/test_benchmark.py, tests/unit/test_benchmark_models.py and dashboard evaluation tests. Manual acceptance remains open; no live inference or provider acceptance claimed. See the [dashboard guide](../../handbook/mbpp-sft.md).
