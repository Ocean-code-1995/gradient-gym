# 1.2.15 · PR 02 — Local and Jobs generation, isolated scoring and exact baseline reuse

**Implemented · manual acceptance pending**. [Roadmap](../README.md#checkpoint-1215--unified-evaluation) · [Architecture](../../architecture.md#unified-evaluation) · Depends on PR 01.

## Outcome

Today a successful custom Spectrum run has no course evaluation action. After this series, compare its pinned Qwen3-0.6B checkpoint with the matching base without retraining. Allow independent model choices and reverse direction. Keep official 1.7B scoring separate. This PR owns local and jobs generation, isolated scoring and exact baseline reuse. No new training methods, certificate claims or paid acceptance jobs.

## Illustrative flow and wireframe

```text
Approved pair → local GPU or HF Jobs → generated answers
                                               ↓
Verified reference cache → isolated local scoring → sealed attempts → paired replay
```

## Proposed file ownership

execution/benchmark.py · pipeline/benchmark*.py · pipeline/quotes.py · execution/providers/huggingface/ · tests/integration/

## Implementation and acceptance

- [x] Define independent single-turn Python generation V1 (not course agent scores). Pin MBPP full/test, ordered IDs, example and tests, prompt, seeds, generation, hardware and software. Quick 8 × 1 diagnostic; Full 257 × 3 per arm. Do not tune on test results.
- [x] Use explicit approval and expiring price review. Validate dependencies before dispatch. No model upload, implicit paid calls, CPU fallback or access tokens in workers. Route official Fundamentals through the existing restricted path only.
- [x] Generate with pinned tokenizers. Never execute generated code on Jobs or host. Require local Docker image before review; isolate each attempt. Persist counts, seeds and task results, not source text. Keep private staging explicit.
- [x] Offer optional reuse only for identical verified reference, protocol and compute. Reject corrupt, partial or stale data. Test fake Jobs, local inference fixtures, missing Docker and replay.
- [ ] Run make check and make web offline; record limitations separately. Manual acceptance: follow the example above with fixtures, verify the shown outcome and no paid dispatch.

Offline coverage: tests/integration/test_benchmark.py, tests/unit/test_benchmark_models.py and dashboard evaluation tests. Manual acceptance remains open; no live inference or provider acceptance claimed. See the [dashboard guide](../../handbook/mbpp-sft.md).
