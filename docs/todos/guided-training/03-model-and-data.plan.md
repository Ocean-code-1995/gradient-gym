# Checkpoint 1.2.9 · PR 03 — Model, Spectrum and data

**In progress · implementation authorized.** [Roadmap](../README.md#checkpoint-129--guided-training-workspace) · [Architecture and folder map](../../architecture.md#guided-training-workspace) · [Design system](../dashboard-ui.plan.md#design-system)

After [Objectives and adaptation strategies](02-objectives-and-strategies.plan.md) → [Training settings and draft actions](04-settings-and-drafts.plan.md)

**Final review:** Use linked, revisitable sections; do not require local downloads for an eligible remote recipe.

## Before → after

Today a model picker, a starting-weights drawer and a saved-selection dropdown can compete for attention. After promotion, show one pinned model, the reviewed mask and the next data decision. No re-selection.

```text
Training → SFT → Spectrum → pick saved mask ─────┐
Model Analysis → save → Promote to training ────┼→ Model → Data
Selections → matched random → Promote ─────────┘
```

## Model and Data · illustrative screens

```text
[1 Model]   2 Data   3 Training   4 Compute   5 Review
Starting weights [Qwen/Qwen3-0.6B ▾] @ c1899de289a0      RUN SUMMARY
[Browse models] [Download from HF]                        SFT · Spectrum
Selection [Spectrum 25% · 98df4ca1 ▾]                     265.7M / 596.0M
✓ Matches pinned revision                                 █████████░░░░ 44.6%
[Inspect selection] [New analysis ↗]                     Matched control available
[Save draft]                                             [Continue to data →]

✓ Model   [2 Data]   3 Training   4 Compute   5 Review
Source [Course traces] [Local JSONL]
Dataset [MBPP teacher traces ▾]     [Inspect dataset]
Grouped by task · split seed 42 · 90% training / 10% validation
Test: separate benchmark, not sampled from training
Assistant only ⓘ   TRL · NLL ⓘ   [View split details]
[Back]                         [Save draft]              [Continue →]
```

## Files and limits

Extract `features/training/steps/{ModelStep,DataStep}.tsx` and `strategies/{Spectrum,RandomControl}.tsx` as needed. Reuse `experiments/StartingWeights.tsx`, `Selections.tsx`, the existing model library, analysis and dataset inspection paths. Do not fork the editor, invent dataset imports or change split algorithms.

## Implementation checklist

- [ ] 1. Resolve every entry path against the selected output root. Pin model, revision and selection ID together; revalidate the mask fingerprint, tensor shapes and counts through existing backend checks before review.
- [ ] 2. Expose matched control as a separate selection with provenance, never a second automatic run. Show actual trainable / total and policy percentage separately. Allow manual and block-range selections.
- [ ] 3. Confirm before replacing incompatible weights or a checkpoint parent. Handle missing, archived or stale references explicitly. Offer local recovery without blocking eligible remote training. Do not trigger downloads or analysis on entry.
- [ ] 4. Keep inspection and preparation explicit. Project dataset, split, supervision and supported losses from the recipe. Preserve YAML-only fields and group boundaries; distinguish Quick limits from configured ratios. No fake validation when validation is off.
- [ ] 5. Route provider-specific data and continuation issues back to the exact field. Keep local full-SFT continuation rules. Preserve the draft on round trips to Analysis or datasets; no submission on return.

## Verification and handoff

- [ ] **Automated:** Test both Spectrum entry paths produce equal normalized recipes. Cover mismatched revisions, archived masks, matched control, cancel, missing local cache, local JSONL on HF, zero validation and group-disjoint splits. Run `make web` and `make check` with synthetic fixtures and mocked provider calls.
- [ ] **Manual:** Promote the example 0.6B selection, inspect its 44.6% budget, navigate to Data and back, and confirm the ID remains. Select the control and verify only that selection is active. Do not create Hub resources, download weights or submit real jobs.
- **Open question:** Should the analysis editor be embedded? Keep a return link to the existing editor to avoid two copies of unsaved edits.
- **Evidence:** Not run. Record results and limitations here before requesting acceptance. After acceptance, document model promotion and data inspection in `docs/handbook/training-workspace.md`.
