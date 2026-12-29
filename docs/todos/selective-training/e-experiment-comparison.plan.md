# Checkpoint 1.2.5e · Generic multi-experiment comparison

**Offline implementation · manual acceptance pending.** [Roadmap and shared checks](../README.md#checkpoint-125--model-analysis-and-selective-training) · [Architecture](../../architecture.md#model-analysis-and-selective-training-proposed)

**Problem.** [Explorer](../../../dashboard/src/features/Explorer.tsx) already requests reports from saved evaluations. Extend that path so a user can pick runs and change the reference without a fixed Full/Spectrum/Random layout, new inference or a second statistics implementation. Compare optimizer, learning rate, dataset size, method, hardware or selection as ordinary dimensions.

```mermaid
flowchart LR
    A["Explorer selection and reference"] --> B["Verify run and evaluation IDs"]
    B --> C["Configuration differences"]
    B --> D["Comparable resource metrics"]
    B --> E{"Compatible paired observations?"}
    E -->|Yes| F["Task differences and uncertainty"]
    E -->|No| G["Available summaries and reason"]
```

## Wireframes · illustrative future runs

```text
Experiment Explorer
    Experiment           Method   Selection    Adaptation    Status
[x] MBPP reference       SFT      Full         —             Done
[x] MBPP targeted        SFT      Spectrum     —             Done
[x] MBPP control         SFT      Random       —             Done
[ ] MBPP alternative     SFT      —            LoRA          Done
[ ] Data analysis        DPO      Spectrum     —             Done
                                             [Compare selected (3)]

Compare Experiments                   Reference [MBPP reference ▾]
[Overview]  [Quality]  [Efficiency]  [Configuration]

Metric                       Reference      Targeted      Control
Mean reward                      …             …             …
Gain vs reference (pp)           —             …             …
95% paired interval (pp)         —             …             …
Training duration (s)            …             …             …
Peak VRAM (GiB)                  …             …             …
Training cost (USD, estimate)    …             …             …
Trainable parameters             …             …             …
Throughput (samples/s)           …             …             …

Configuration differences                 [Show unchanged]
selection.strategy              full        spectrum        random
selection.top_percent            —             25             —
selection.seed                   —             —             42
selection.match_selection_id     —             —         selection-example
```

Show arbitrary run names, stable short IDs and an evaluation chooser where ambiguous. Future LoRA and DPO rows illustrate extensibility, not current support. Keep failed and partial attempts visible with reasons. Surface reference identity, units, observation count, missing values and filters.

```text
Quality · paired changes vs selected reference
                         no change    practical threshold ⓘ
                             │           ┊
Run B                    ├───│───●───────┤
Run C                 ├──●───┤           ┊
                             0                     gain (pp)
[Task outcomes] [Training and validation losses by stage-local step]

Efficiency · saved measurements only
Training time (s)                    Peak allocated (GiB)
Reference  ██████████ 54.58           Reference  ██████████ 16.04
Targeted   Awaiting measurement       Targeted   Awaiting measurement
Control    Awaiting measurement       Control    Awaiting measurement

Mean reward ↑
            │           ● B
            │                         ● A
            │       ● C
            │                 ● D
            └────────────────────────────────→ Training cost
X [Training cost ▾]   Y [Mean reward ▾]   Colour [Selection ▾]
```

The scatter is a separate four-run illustration. Mark the preferred direction for each axis. A cost-quality frontier is descriptive, not evidence of superiority. Omit missing points with a count; never mix estimates and invoices silently. Do not draw comparative loss curves for incompatible objectives or connect missing validation observations as measurements.

## PR 06 · Comparison backend and statistical eligibility

[Current replay](../../../src/gradient_gym/pipeline/analysis.py) groups evaluations by experiment and protocol, then reports each SFT model versus its own base. Preserve that report. A direct contrast needs the selected candidate observations on both sides, not the difference of two reported gains. For example, with identical task weights, candidate scores [0.5, 1] minus reference [0, 1] give differences [+0.5, 0] and mean +25 pp.

- [ ] Resolve authorized root, run, evaluation and arm IDs plus direction. Verify each artifact and lineage independently. Permit different experiment IDs only through the new compatibility checks. Return availability and reasons per metric, not a single global eligibility flag.
- [ ] Require matching task set, scoring, sampling, attempts and protocol plus verified observations for paired inference. A historical base-relative interval cannot be subtracted from another interval to get a new one. Follow [observation integrity](../evaluation-observation-integrity.plan.md); show summary-only vs damaged data explicitly.
- [ ] Join exact task and planned-attempt identities. Reject duplicates, gaps and mismatches; never silently intersect. Aggregate attempts within tasks using the declared scoring policy, then bootstrap paired task differences. Persist both source hashes, direction, task set, seed, draws and method version. Distinguish task uncertainty from training-seed variability.
- [ ] Offline tests: direct Full/Spectrum, random/Spectrum and Full/random contrasts, reversed sign and interval, ties, changed protocols, missing rows and summary-only fixtures. Preserve the old report. If evaluation source changes invalidate baseline reuse, record that requirement for PR 08.
- [ ] Manual: replay the two-task example in both directions, then remove one observation. Expect +25 pp, −25 pp, then a blocked contrast with the original reports still accessible.

## PR 07 · Generic multi-experiment dashboard

- [ ] Surface effective selection, parent, mask fingerprint and added/removed counts in generic configuration differences. Link to the saved mask when available. Verify a modified recommendation appears as Custom, never pooled with unmodified Spectrum.
- [ ] Extend Explorer with a reusable comparison route, reference picker and typed backend eligibility reasons. Never initiate inference on selection or reference changes. No hard-coded experiment names.
- [ ] Reuse the paired engine and threshold labels. Show better/worse/tied counts, confidence intervals and limitations. Label multiple exploratory contrasts; do not infer equivalence from overlapping intervals.
- [ ] Add configuration diff, metric table, stage-aligned loss overlays and selectable scatter axes. Keep comparison components independent of Spectrum; link method-specific details by capability. Use accessible tables, stable run colors, line styles, typed tooltips and mobile scrolling.
- [ ] Offline tests: change reference, mixed methods, different benchmarks, missing vs zero, summary-only, sparse events, stale queries, corrupt records, incompatible cost bases and duplicate selections.
- [ ] Manual: compare three fixtures, then two optimizer-only runs. Add an incompatible fourth run: configuration stays visible, paired quality shows why unavailable. Check both themes, keyboard navigation and no dispatch.

**Evidence:** [Offline review and limitations](quick-review.md). Checklists remain acceptance criteria, not claims of live verification. After acceptance: `docs/handbook/e-experiment-comparison.md`.
