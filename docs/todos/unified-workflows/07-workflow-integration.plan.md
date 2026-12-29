# Checkpoint 1.2.6 · PR 07 — Navigation, accessibility and workflow acceptance

**Implementation · [PR #50](https://github.com/Ocean-code-1995/gradient-gym/pull/50) · manual acceptance pending.** [Roadmap](../README.md#checkpoint-126--unified-experiment-workflows) · [Architecture](../../architecture.md#unified-experiment-workflows) · [UI conventions](../dashboard-ui.plan.md#design-system)

Previous: [Experiment grouping, duplication, differences and drafts](06-experiment-workspace.plan.md)

## Problem and outcome

Before: the user switches unrelated screens, copies hashes and searches flat history. After: every supported entry point opens the same draft with context, keeps navigation reversible and reaches a separate review without starting work.

## Workspace shell · proposed

```text
┌──────────────────────┬──────────────────────────────────────────────────┐
│ ◉ Gradient Gym       │ Workspace / Overview      Root [Local runs ▾]     │
│ ＋ New Run           │ Quick · SFT · Qwen3-1.7B         [Operations]   │
│ Overview             │                                                  │
│ LIBRARY              │ Open saved draft                     [Resume]   │
│ ◇ Models             │ MBPP Parameter Efficiency                         │
│ ▤ Datasets           │ SFT · Spectrum 25% · Seed 42                     │
│ ⛶ Model Analysis     │                                                  │
│ ◫ Selections         │ Recent runs · status · training / validation     │
│ EXPERIMENTS          │ [Open run] [Compare]                              │
│ ◉ Experiments        │                                                  │
│ ∿ Live Runs          │                                                  │
│ ▥ Compare            │                                                  │
│ RECENT               │                                                  │
│ MBPP Efficiency      │                                                  │
│ Agent Tool Calling   │                                                  │
│ ⚙ Settings           │                                                  │
└──────────────────────┴──────────────────────────────────────────────────┘
```

Use shared Library tabs, Explorer filters and run detail, not one service per label. Overview can be the existing workspace landing page. Live Runs filters by active status. Compare opens existing offline comparisons. Evaluation stays reachable from the checkpoint and run. Datasets lists supported course and managed local inputs with inspection; no new ingestion system. Settings exposes existing preferences. Hide unsupported destinations rather than creating empty pages.

```mermaid
flowchart TD
  Model[Select Qwen3-1.7B] --> Analyze[Analyze with Spectrum]
  Analyze --> Masks[Save named mask and matched control]
  Masks --> Use[Promote to training]
  Dataset[Dataset first] --> Draft
  Checkpoint[Continue from checkpoint] --> Draft
  Use --> Draft[Choose or create experiment]
  Draft --> Configure[Configure training]
  Configure --> SFT[Review training]
  SFT --> Gate{Explicit submission?}
  Gate -->|No| Stop[Keep draft]
  Gate -->|Yes, simulated in tests| Train[Submit training job]
  Train --> Eval[Separate evaluation review]
  Eval --> Compare[Evaluate and compare]
  Compare -. future only .-> Future[DPO or GRPO]
```

## Action labels and recovery states

```text
Analysis     [Save selection] [Promote to training →]  ⓘ Opens draft only
Builder      Draft · No job submitted                  [Review training →]
Review       HF Jobs · Cost and destination visible    [Submit training job · paid]

Models ⋯     [Remove from library…]  Keep local files
             [Delete local weights…] Review dependencies and disk space
Blocked      Active scan · [View dependencies]         [Cancel]
After delete Analysis saved · Local weights missing    [Download pinned revision]
```

## Integration boundaries

Keep [AppShell](../../../dashboard/src/app/AppShell.tsx) responsible for navigation and composition, not training rules or transport. Preserve current run links, analysis and Explorer routes. Keep the selected root, stable resource IDs and view state separate from draft content. Never put secrets, raw YAML or approval tokens in URLs. Follow the [dashboard design system](../dashboard-ui.plan.md#design-system): graphite surfaces, mint primary action, Geist, tabular Geist Mono, quiet tables, accessible ⓘ help and drawers. No wholesale restyle, new telemetry pipeline or live provider tests.

## Offline walkthrough

1. Open a fixture library. Select Qwen3-1.7B, open a saved analysis, adjust the cutoff and restore 25%. Expect no new decomposition or network call.
2. Save Spectrum and a matched control. Verify distinct IDs and equal budgets. Choose Promote to training on the ranked selection without copying a hash. Check the draft identity and verify no job or quote exists.
3. Create MBPP Parameter Efficiency. Select Quick, inspect the grouped dataset and compare local and simulated HF review. Names survive; switching provider invalidates the old approval. Stop before any live confirmation.
4. With a fixture worker only, replay training, sparse validation and checkpoint verification. Open evaluation separately. Compare the three fixture arms with different references. Summary-only evidence shows its limitation, not a fabricated interval.
5. Duplicate Full and compare it with Continue from B. Expect original input versus trained weights. Restore a saved draft, test a missing resource and confirm DPO/GRPO remain unavailable.

6. Using disposable fixtures, remove and restore a listing, then attempt deletion during a scan. Expect a blocker. Release the lease, cancel once, then confirm a fresh preview. Verify preserved selections, history and shared files, unavailable local actions, and explicit pinned re-download recovery.

## Implementation and acceptance

- [ ] Connect named routes, breadcrumbs, active highlights, back/forward, refresh and missing-resource states. Keep recent projects separate from operations. Restore focus, scroll and filters; confirm before leaving dirty selections or drafts.
- [ ] Preselect inputs for library, dataset, selection, experiment, duplicate and checkpoint paths. Preserve the distinction between duplicate and continue. Root changes clear stale queries, quotes and subscriptions. Navigation never dispatches work.
- [ ] Exercise loading, empty, offline, cancelled, denied and retry states. Ignore late results after switching runs. Preserve sparse training/validation events, measured zeros, stable colors, stage-local steps and accessible data summaries.
- [ ] Keep Promote to training consistent across analysis and saved selections. Reserve Submit training job for final confirmation. Test save failure and dirty-draft cancellation without navigation or dispatch.
- [ ] Separate destructive actions from promotion. Focus Cancel by default, support Escape, restore focus to a surviving control and announce blockers or reclaimed bytes. Refresh all affected views after removal, deletion and re-download.
- [ ] Verify keyboard-only navigation, focus trapping and restoration, Escape, visible focus, hover/focus/tap info, mobile drawer, reduced motion, dark/light/system themes, readable heatmap alternatives and sticky summary that never covers controls.
- [ ] **Automated:** Run make check and make web. Add integration fixtures with fake cache, Hub, device, worker and clock. Test shared versus managed ownership, stale deletion confirmation and promotion with missing weights. Assert zero live network, writes to external services or billed operations. Verify CLI-created runs, refresh, duplicate delivery, stale quote rejection and historical summary-only comparisons.
- [ ] **Manual:** Follow the [offline walkthrough](#offline-walkthrough) at desktop and narrow widths. Record expected versus actual results, keyboard issues and screenshots without secrets. Separate any real hardware checks from this acceptance.

**Open question:** Should Compare become a top-level page? Start with a deep link into Explorer and share the same selection and reference state.

**Evidence:** Offline `make check` and `make web` passed. Navigation, dataset selection and destructive-action review. Desktop and narrow-screen keyboard walkthroughs remain open. Unchecked items are acceptance criteria, not claims of coverage. No paid work or publication. After explicit acceptance: `docs/handbook/workflow-integration.md`.
