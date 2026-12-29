# Checkpoint 1.2.6 · PR 06 — Experiment grouping, duplication, differences and drafts

**Implementation · [PR #49](https://github.com/Ocean-code-1995/gradient-gym/pull/49) · manual acceptance pending.** [Roadmap](../README.md#checkpoint-126--unified-experiment-workflows) · [Architecture](../../architecture.md#unified-experiment-workflows) · [UI conventions](../dashboard-ui.plan.md#design-system)

Previous: [Checkpoint catalog, destinations and lineage](05-checkpoints-and-lineage.plan.md) · Next: [Navigation, accessibility and workflow acceptance](07-workflow-integration.plan.md)

## Problem and outcome

Before: probes, training and evaluations appear in flat history; recreating a comparison means re-entering settings. After: open the research question, duplicate a run, change one choice, inspect effective differences and save a resumable configuration draft.

## Grouping and controlled changes

```text
Experiments / MBPP Parameter Efficiency             [+ New run]
[Runs] [Drafts] [Comparisons]                  [Show operations]
├─ 01 SFT Full · Seed 42                   [Duplicate run] [Open]
│     Configuration · Training metrics · Checkpoint · Evaluation
├─ 02 SFT Spectrum 25% · Seed 42            [Duplicate run] [Open]
│     Configuration · Training metrics · Checkpoint · Evaluation
└─ 03 SFT Random Matched · Seed 42          [Duplicate run] [Open]
      Configuration · Training metrics · Checkpoint · Evaluation
[Compare selected]     Reference [Full ▾]

Illustrative controlled edit
- Selection: Full
+ Selection: Spectrum Top 25%

Compared with: Full SFT · Seed 42
Setting                  Previous                Current
Selection                Full                    Spectrum
Trainable parameters     1,720,574,976           663,486,464
Trainable percentage     100%                    38.6%
Output repository        …full                   …spectrum
All other training settings identical.          [Show unchanged]

Draft · Last saved 10:42     [Save draft] [Discard…] [Review changes]
```

Show the identical-settings claim only after resolving **both** configurations, including profile overrides, revisions, preprocessing, seeds, objective and scheduling. Separate planned budgets from measured counts. Missing evidence means “unknown”, not “same”. New destinations shown above are illustrative and must be confirmed.

```mermaid
flowchart LR
  Run[Previous run] -->|Duplicate inputs| Draft
  Run -->|Continue from output| Child[New child draft]
  Draft --> Save[Versioned local draft]
  Save --> Restore[Revalidate references]
  Restore --> Diff[Effective comparison]
  Diff --> Review[Fresh review]
  Run --> Explorer[Saved evidence comparison]
```

## Contract and exclusions

Duplicate starts from the **original input**, not the trained output. Record copied-from provenance separately from parent weights. Store validated drafts under the selected output root with opaque IDs, schema version and optimistic revision checks. Keep draft persistence separate from sealed run manifests and mutable form text. Never persist tokens, signed URLs, approvals, expiring quotes, operation handles or raw private examples. No automatic sweeps, autosubmission, database or new statistical engine.

## Implementation and acceptance

- [ ] Project grouped history from ExperimentReader and manifests by experiment ID, not slug or label. Sort runs by UTC, retain short IDs and expose failed actions, probes and unlinked legacy records. Keep explicit evaluation choices per checkpoint.
- [ ] Build duplicate from resolved inputs where verified. Preserve split policy, pinned data/model and method settings. Reset run IDs, timers, credentials, quotes and output targets. Show missing resources and provider restrictions before review.
- [ ] Compute normalized field differences in Python. Reuse the builder and Explorer comparison components. Keep pre-run configuration review distinct from post-run paired inference.
- [ ] Implement explicit save, list, restore and discard with atomic writes, root isolation and version conflicts. Validate before saving. Protect unsaved edits on navigation. Revalidate on restore; block stale selections and require new approval.
- [ ] **Automated:** Run make check and make web for repeated labels, mixed groups, old records, stale drafts, conflicting saves, changing roots, deleted resources, secret exclusion and unchanged vs unavailable. Verify duplicate cannot overwrite original output.
- [ ] **Manual:** Duplicate Full, select Spectrum, save and reopen after browser restart. Expect original base weights, identified selection difference and fresh destination. Change only accumulation: expect the effective batch impact. Restore after removing a fixture resource: block review without losing edits.

**Open question:** Should invalid YAML be recoverable across browser restarts? Keep it in memory only for now; persist validated allowlisted drafts.

**Evidence:** Offline `make check` and `make web` passed. Grouped runs, copied inputs, normalized differences and optimistic draft revisions. Unchecked items are acceptance criteria, not claims of coverage. No paid work or publication. After explicit acceptance: `docs/handbook/experiment-workspace.md`.
