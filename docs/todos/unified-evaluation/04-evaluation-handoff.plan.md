# 1.2.15 · PR 04 — Training handoff and progress

**Implemented · manual acceptance pending**. [Roadmap](../README.md#checkpoint-1215--unified-evaluation) · [Architecture](../../architecture.md#unified-evaluation) · Depends on PR 03.

## Outcome

Today a successful custom Spectrum run has no course evaluation action. After this series, compare its pinned Qwen3-0.6B checkpoint with the matching base without retraining. Allow independent model choices and reverse direction. Keep official 1.7B scoring separate. This PR owns training handoff and progress. No new training methods, certificate claims or paid acceptance jobs.

## Illustrative flow and wireframe

```text
✓ Training completed · Qwen3-0.6B · SFT · Spectrum 25%
Private checkpoint verified · Not evaluated
[Evaluate Model →] [Download] [Duplicate run]
Evaluation   Reference ███░ 6/8    Candidate ░░░░ 0/8
Model loading → Generation → Isolated scoring → Analysis → Results
▸ Hardware utilization   ▸ Execution logs
```

## Proposed file ownership

dashboard/src/features/runs/RunDetail.tsx · features/compute/RemoteRun.tsx · features/evaluation/ · pipeline/remote.py

## Implementation and acceptance

- [x] From training preselect pinned original and exact candidate. Keep model choices editable. Do not retrain or fetch weights just to open the page.
- [x] Render observed progress, cached role, waiting and failure states, cancellation and recovery. Never mark provider completion as successful scoring.
- [x] Test handoff, navigation, live updates, missing observations and no automatic launch. Check the existing Spectrum checkpoint opens directly.
- [ ] Run make check and make web offline; record limitations separately. Manual acceptance: follow the example above with fixtures, verify the shown outcome and no paid dispatch.

Offline coverage: tests/integration/test_benchmark.py, tests/unit/test_benchmark_models.py and dashboard evaluation tests. Manual acceptance remains open; no live inference or provider acceptance claimed. See the [dashboard guide](../../handbook/mbpp-sft.md).
