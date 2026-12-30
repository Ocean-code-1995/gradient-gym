# 1.2.13 · PR 06 — Evaluation, comparison and workflow acceptance

**Implemented · [#67](https://github.com/Ocean-code-1995/gradient-gym/pull/67) · manual acceptance pending** · [Roadmap](../README.md#checkpoint-1213--lora-and-interactive-adapter-configuration) · [Architecture](../../architecture.md#lora-adaptation) · Requires [PR 05](05-checkpoints-and-jobs.plan.md)

## Problem and outcome

Before: existing comparisons understand ordinary checkpoints and saved selections. After: evaluate a verified merged LoRA candidate against its own pinned base and compare quality and cost across compatible runs. Do not create a separate LoRA benchmark or infer that fewer parameters improve quality.

```mermaid
flowchart TD
  S[SFT] --> F[Full]
  S --> P[Spectrum]
  S --> R[Matched random]
  S --> L[LoRA explorer and placement]
  L --> B[Review adapter budget]
  B --> D[Shared data and training settings]
  F --> D
  P --> D
  R --> D
  D --> H[Compute and explicit review]
  H --> T[Train and monitor]
  T --> C[Verified standalone candidate]
  C --> E[Separate evaluation approval]
  Base[Pinned untouched base] --> E
  E --> A[Existing paired comparison and run explorer]
```

## Proposed study, not measured results

| Arm | Strategy | Comparison purpose |
| --- | --- | --- |
| Baseline | Untouched pinned base | Shared reference, no training cost |
| A | Full SFT | Unrestricted update |
| B | Spectrum 25% | Selected original matrices; record actual fraction |
| C | Seeded random | Match B by family and trainable budget |
| D | LoRA Balanced | r16, alpha 32, dropout 0.05, Q/K/V/O, all blocks |

Use the same model revision throughout a comparison. A 1.7B full run is not the control for a 0.6B adapter. The Q+V examples in PRs 01–05 illustrate arithmetic, not arm D. Do not present D as parameter-matched to B. Keep selection overhead, training time, merge/export and end-to-end provider runtime separate.

### Run detail and generic comparison wireframes

```text
SFT · LoRA r16 · Seed 42                      Verified merged model
Base [pinned revision]   Candidate [verified revision]   [Inspect adapter]
[Review evaluation] → GPU / timeout / exposure → [Separate confirmation]

Experiment Explorer / Compare runs                     [Choose runs]
Reference: untouched base              Protocol [matched ✓]
Strategy        Score   Δ vs base (pp)   95% paired CI   Trainable
Base              —          —                —              —
Full              —          —                —              —
Spectrum          —          —                —              —
Random            —          —                —              —
LoRA              —          —                —              —
[Quality] [Efficiency] [Configuration differences]
Quality: existing paired distribution + whiskers · zero and practical threshold
Efficiency: train seconds | samples/s | peak VRAM | cost | artifact bytes
[Train / validation loss by optimizer step]   [Inspect per-task outcomes]
No observations yet · missing values are not zero
```

Populate from selected runs, not hard-coded strategy slots. Label estimated versus billed cost, adapter versus merged size and effective precision. Show descriptive run metrics even when incompatible; disable invalid paired contrasts with specific reasons. No new statistics from aggregate-only course results.

## Proposed folder structure

```text
src/gradient_gym/
  models/checkpoints.py                  verified candidate resolution
  pipeline/contrasts.py                   compatibility and efficiency records
  artifacts/comparisons.py                evidence and historical replay
  evaluation/comparison/paired.py         reuse existing paired analysis
dashboard/src/features/
  contrasts/CompareRuns.tsx               generic strategy labels and metrics
  evaluation/                             reuse evidence and interval plots
  training/                               complete workflow regression tests
tests/integration/                        synthetic comparison and fake Jobs
```

## Implementation checklist

- [ ] Resolve verified merged weights once, never attach adapters twice. Check tokenizer, base, protocol, generation settings, test identities and scoring compatibility. Preserve course eligibility rules; no implied certificate approval.
- [ ] Fix MBPP task-group split, examples, prompt versions, seed policy, update/token budget and evaluation protocol before comparing. Document strategy-specific hyperparameters and hardware. Keep test tasks out of tuning; Quick is integration evidence only.
- [ ] Pair by task with attempts grouped within task. Use the [existing statistical design](../../statistical-evaluation.md); report effect size, uncertainty, practical threshold, regressions and limitations. A single checkpoint pair does not measure training-seed variation. Require a direct paired contrast before claiming one strategy beats another.
- [ ] Preserve historical replay. If evaluation source changes affect the protocol fingerprint, require fresh compatible baseline inference for new comparisons. Do not fabricate missing samples or pool incompatible baselines.
- [ ] Test full/saved/LoRA drafts, naming, validation, explicit approvals, monitoring, failure recovery, offline local and mocked remote evaluation, mismatched base rejection and missing metrics. Verify CLI and UI agree.
- [ ] Manual: restore a Balanced draft, inspect one matrix, change a target, save and reopen. Replay a fake training/evaluation pair and inspect quality and efficiency. Select a different-sized base and confirm the block reason. No paid confirmation.
- [ ] Keep Spectrum-guided adapter placement, repeated training campaigns and new objectives separate from this checkpoint.

## Verification and handoff

- [x] Run `make check` and `make web` with offline fixtures. Record results and limitations here. No paid jobs, Hub writes or downloads for acceptance.
- [ ] Complete the manual scenario above and request explicit user acceptance. Only then add “Evaluation, comparison and workflow acceptance” to the LoRA guide in the [handbook](../../handbook/README.md).

Offline evidence: mock Jobs training, download and course evaluation; comparison and missing metric tests. Human acceptance pending. No live GPU run or Hub publication verified. Remaining checklist items are review criteria, not claims of manual verification.
