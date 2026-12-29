# FC-06 · Paired comparison and candidate freeze

**Draft** · [Roadmap and shared checks](README.md) · [Architecture](../../architecture.md#final-certificate-proposed)

Illustrative: eight attempts yield 2/8 base and 4/8 candidate successes. That contributes one paired task difference of +0.25, not eight independent tasks.

```mermaid
flowchart LR
    A["Per-attempt rewards"] --> B["Mean per model and task"]
    B --> C["Paired task differences"]
    C --> D["Bootstrap interval"]
    D --> E["Decision and frozen revision"]
```

## Contract and limits

Use only FC-01 development tasks for selection. Predeclare repetitions, seeds, primary comparison, practical margin and decision rule. Compare each candidate with the base in the same job. For direct method claims use matched conditions and common tasks. Development intervals are exploratory after selection, not hidden grading.

## Implementation and acceptance

- [ ] Join on task and protocol, check planned attempts, grade errors and duplicate identities. Reconcile missing logs; never drop failures or invent observations.
- [ ] Average rewards within task, subtract base, then average across tasks equally. Resample paired tasks with replacement at the original task count, 5,000 draws, pinned seed and upstream quantile convention. Verify against official output.
- [ ] Show gain, 95% interval, zero and labeled practical threshold, task wins/ties/losses, termination reasons and difficulty breakdown. Plot real differences separately from bootstrap draws. Show selection overhead, wall time, GPU cost, VRAM and throughput.
- [ ] Report seed variability separately. Without replicated runs, limit claims to observed weights. Compare Spectrum with full and random controls; require a prespecified non-inferiority margin to claim preserved quality.
- [ ] Freeze one eligible revision, dataset and protocol hashes and rationale before public evaluation. If no viable candidate, stop for review rather than searching public scores.
- [ ] Offline tests: all ties, asymmetric attempts, incomplete logs, conflicting protocols, known paired effects and deterministic replay.
- [ ] Manual review: replay a synthetic comparison in CLI and dashboard. Expect identical estimates and explicit warnings for incomplete pairs; inspect the frozen decision.

**Evidence:** Not run. Record commands, results, limitations and explicit acceptance separately. After acceptance: `docs/handbook/final-certificate/comparison.md`.
