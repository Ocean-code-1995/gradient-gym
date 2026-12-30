# Checkpoint 1.2.10 — Interactive dataset split editor

**Awaiting manual acceptance.** [Roadmap](README.md#checkpoint-1210--interactive-dataset-split-editor) · [Architecture](../architecture.md#dataset-split-editor) · [Guided Data step](guided-training/03-model-and-data.plan.md) · [Design system](dashboard-ui.plan.md#design-system)

## Problem and outcome

Before: [DataStep](../../dashboard/src/features/training/steps/DataStep.tsx) edits validation alone. A reader must infer the remainder and why Quick can show 16/8 alongside 90/10.

After: in Training → Data, click at 80%, drag the divider there, type 80 under Training, type 20 under Validation, or choose 80/20. All yield the same grouped split (0.8, 0.2, 0). The draft, YAML, summary and next review agree. Nothing starts or downloads.

One reusable editor, independent of objective and weight strategy. No new splitter, evaluation protocol, automatic tuning, provider, training method or chart dependency. Reserving test groups does not implement scoring on them.

## Wireframes

Illustrative only. Use mint for training, purple for validation and blue for internal test, with text labels, distinct handles and tabular Geist Mono values. Bar widths represent **requested proportions**, not realized counts.

### Course traces · external test

```text
✓ Model   [2 Data]   3 Training   4 Compute   5 Review

Dataset split                                      ⓘ
Training                  Validation          Test
90%                       10%                 External
┌──────────────────────────────────────────────────┐
│█████████████████████████████████████████████│░░░░│
└─────────────────────────────────────────────●────┘
0%                      50%                   90% 100%

Training [−  90  +] %       Validation [−  10  +] %
[100 / 0]   [95 / 5]   [✓ 90 / 10]   [80 / 20]

Grouped by task_id · Split seed 42    [View split details]
✓ External MBPP benchmark excluded from this allocation.
```

```text
Before   █████████████████████████████████████████████│░░░░  90/10
         Click at 80% or drag the handle left
After    ████████████████████████████████████████│░░░░░░░░░  80/20
         Training 80%                         Validation 20%
```

### Internal holdout · compatible local JSONL

```text
Dataset split                                      ⓘ
Training 70%           Validation 15%       Test 15%
███████████████████████████████████│░░░░░░░│▒▒▒▒▒▒▒
                                   ●       ●
                                  70%     85%
Train [− 70 +] %   Validation [− 15 +] %   Test [− 15 +] %
[80 / 10 / 10]    [✓ 70 / 15 / 15]    [60 / 20 / 20]
ⓘ Test groups are reserved, not used for tuning.
```

### Effective profile and recovery states

```text
Configured source       90% train · 10% validation · external test
Effective Quick profile            Required groups     Availability
Training                                 16           Not checked
Validation                                8           Not checked
Test                         External benchmark       Separate
ⓘ Quick selects groups after splitting. It does not change the ratio.

Example after preflight failure:
Only 5 validation groups available; Quick needs 8.
[Edit split]   [Go to Training to change profile]

Development · 100 / 0
██████████████████████████████████████████████████●
Validation off · no validation schedule or validation loss.
```

For example, 100 distinct tasks at 90/10 produce pools of 90 and 10, from which Quick uses 16 and 8. At 95/5 those same tasks cannot support Quick. Never move tasks between partitions to satisfy limits.

### Narrow screen / touch

```text
Dataset split                    ⓘ
███████████████████████████│░░░
                           ●
Training             [− 90 +] %
Validation           [− 10 +] %
Test                  External
[100/0] [95/5] [✓90/10] [80/20]
Quick requires 16 train / 8 val
[View split details ▾]
[Back] [Save draft] [Next]
```

Stack a third input when applicable. Wrap presets and keep the sticky footer clear of focused controls. Put shared InfoHint guidance on hover, focus and tap: “All traces of a task stay together.” Details explain seed, rounding, external test and profile limits.

## Interaction contract

| Input | Result |
|---|---|
| Click or tap track | Move nearest divider to that position; tie goes to focused/last active divider, otherwise left. Clamp to legal bounds. |
| Drag divider | Capture pointer; use horizontal position relative to track, clamp, snap to 1 percentage point. Live preview; release commits once. Escape or pointer cancellation restores prior values. |
| Number or −/+ | Show both/all three editable fields. Buttons and arrows change 1 point. Enter or blur commits valid typing; Escape cancels. Never coerce blank text to zero. |
| Preset | Apply one complete split; indicate exact match with pressed state and checkmark, otherwise Custom. |
| Keyboard | Tab through named sliders in stable order; arrows ±1, Home/End to legal bounds. Read out current partition names and percentages, not just cumulative positions. |

- Two-way: keep test at zero. Training → 85 gives 85/15; validation → 5 gives 95/5. Development permits training → 100. Keep training positive (minimum 1% for whole-point edits).
- Three-way: handles represent train and train + validation. At 70/15/15 moving the first to 75 gives 75/10/15; moving the second from 85 to 90 gives 70/20/10. No crossing. If handles coincide, provide separate focus and touch targets and numeric recovery.
- Direct three-way edits: changing train or test takes the difference from validation, leaving the opposite end fixed. Changing validation takes it from training, holding test fixed. Explain bounds inline; reject impossible entries rather than silently adjusting another field. Presets may replace all three.
- Total must be 100%. Use exact whole-point arithmetic for whole-point edits. Preserve fractional YAML values on load, navigation and unrelated edits; never round a fixed neighbor. Preserve seed, grouping, revisions, selection and unrelated recipe fields. Show accessible inline errors for invalid, nonfinite or impossible edits; disable save/review while unresolved.
- Use accessible sliders with dynamic bounds, visible focus, adequate touch targets, vertical page scrolling and reduced motion. Tooltip on focus/drag/hover: percentage and verified group count only when available. Never rely on color, hover or dragging alone.

## Ownership and folder structure

```text
dashboard/src/
├── features/
│   ├── data/split/                   proposed shared controls
│   │   ├── DatasetSplitEditor.tsx     labels, inputs, presets and help
│   │   ├── SplitTrack.tsx             pointer, touch and keyboard interaction
│   │   ├── splitEdits.ts              pure boundary and percentage edits
│   │   ├── splitEdits.test.ts
│   │   └── DatasetSplitEditor.test.tsx
│   ├── training/steps/DataStep.tsx    recipe binding and effective summary
│   └── experiments/                  existing draft, builder and workflow tests
├── api/client.ts                     normalized split fields
├── ui/InfoHint.tsx                   shared guidance
└── style.css                         scoped styles using theme tokens
```

```mermaid
flowchart LR
  Inputs[Bar · numbers · presets] --> Edit[One validated edit]
  Edit --> Draft[Recipe data.split]
  Draft --> Inputs
  Draft --> Views[YAML · save · restore]
  Draft --> Builder[Python profile and capability checks]
  Builder --> Summary[Effective limits or correction]
  Draft --> Review[Explicit review and grouped preflight]
```

The editor receives values and emits one change. Only temporary drag position and unfinished text are local. Render synchronized previews from the pending edit; commit through the existing draft change path, invalidate stale approval, and avoid a builder request per pixel. Clear transient edits on root, draft or source replacement. Do not let a pending edit launch or save the previous recipe.

## Backend constraints

- [Recipe](../../src/gradient_gym/config/models/recipe.py): fractions, not percentages. Keep grouped task IDs and split seed separate from training and selection seeds. External MBPP is outside the denominator. For imported nonzero test fractions never silently erase a holdout; show a conflict and require explicit conversion to course mode or a compatible local source.
- [Capabilities](../../src/gradient_gym/execution/capabilities.py): remote MBPP disallows internal test and local JSONL. Preserve existing local recipes. Keep external benchmark status distinct from course evaluation eligibility.
- [Profiles](../../src/gradient_gym/config/profiles.py): Quick requires validation. Disable 100/0 in Quick with a visible reason; reject equivalent direct edits and explain incompatible restored drafts. Offer Development without switching automatically. At zero validation clear training.eval_steps in the same edit; re-enabling validation must not resurrect a discarded schedule. Smoke is synthetic.
- [Grouped allocator](../../src/gradient_gym/data/splitting/grouped.py): Python rounds each holdout up to whole tasks, then limits Quick. Positive training percentage alone does not guarantee a training task remains. Surface backend errors. Distinguish configured percentages, required profile limits and measured counts. Show “Not checked” if matching evidence is absent or stale. No eager data fetch or inferred counts.

## Ordered implementation checklist

- [x] 1. Confirm normalized split fields and profile inputs. Add pure edits and tests for bounds, complements, rounding, fixed neighbors, ties and fractional round trips.
- [x] 2. Build the two-way editor, presets, numeric entry, pointer capture, cancellation, keyboard semantics and accessible help.
- [x] 3. Add local three-way mode, adjacent redistribution, overlapping-handle recovery and explicit source/provider conflict handling.
- [x] 4. Replace the validation-only control in DataStep. Connect draft, YAML, zero-validation scheduling, effective summary, save/restore, review invalidation and errors. Keep existing dataset inspection.
- [ ] 5. Test desktop, narrow and touch layouts, both themes, System and reduced motion. Preserve focus and typed corrections. Verify no unintended backend work.
- [ ] 6. Record automated results and limitations below, then request hands-on acceptance before handbook conversion.

## Verification and acceptance

**Automated checks:** Run `make web` and `make check`. Exercise click/drag/keyboard/numeric/preset equivalence, invalid input, cancelled gestures, 100/0 and Quick rejection, 80/10/10, coincident boundaries, stale counts, YAML restore and no approval reuse. Keep [group split tests](../../tests/unit/test_group_splits.py) green for disjoint, order-independent IDs. Mock provider calls and assert zero submissions, downloads or repository writes.

**Manual · pending:**

- [ ] Restore a saved Spectrum Quick draft. Move 90/10 to 80/20 by click, drag and numeric edit. Confirm equivalent YAML, unchanged mask and separate Quick limits. Save and restore.
- [ ] Switch to Development and choose 100/0. Confirm validation scheduling disappears. Return to Quick and verify an actionable block until validation is restored.
- [ ] With a synthetic local fixture, exercise both three-way examples and a rejected out-of-range edit. Changing provider must not drop the holdout. Verify keyboard and narrow touch operation without horizontal overflow.
- [ ] With mocked review only, edit the split after a quote. Confirm fresh review is required. Never submit a paid job.

**Count evidence:** The builder provides profile limits rather than verified allocation counts. The Data step labels the limits and defers exact counts to preflight or prepared artifacts.

**Evidence:** Offline `make check` (305 Python tests) and `make web` (50 dashboard tests, type checks and build) passed. No live services, GPU, browser layout or manual accessibility checks. Manual acceptance remains open. After explicit acceptance, document the Data step in `docs/handbook/training-workspace.md` and link it from the [handbook](../handbook/README.md).
