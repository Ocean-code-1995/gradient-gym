# Checkpoint 1.2.14 — Global New Run entry point

**Awaiting acceptance** · Implementation approved by user · One dashboard PR · [Roadmap](README.md#checkpoint-1214--global-new-run) · [Architecture](../architecture.md#global-new-run)

## Problem and outcome

Today, starting over requires knowing to open Training, find its New run button and type a group into Experiment. Loading and duplication live in Experiments. The sidebar does not distinguish starting from returning.

**Before:** while inspecting a completed Full SFT run, a researcher opens Training and finds an unfinished Spectrum draft. Changing its settings risks losing work.
**After:** choose **+ New Run → Duplicate existing run**, select the Full SFT run and keep its experiment. If edits are pending, cancel and save them first. Continue into Model, choose LoRA r16, edit the copy label and review the new run. The original run stays immutable.

Example grouping (illustrative; no runs created by this plan):

```text
MBPP Adaptation Study
├─ Full SFT
├─ Spectrum 25%
├─ Random control
├─ LoRA r8
└─ LoRA r16
```

An experiment groups runs. A run has its own identity. Typing a new group name does not create a record. Continue opens an editor; Save draft persists settings; only the existing submission flow starts work.

## Wireframes

Desktop sidebar and mobile Menu share one action directly below the logo. Keep the existing section order, recent entries and active-page highlight. Training returns to current work; Experiments manages history and drafts. Route the workspace New run shortcut through the same dialog.

```text
Gradient Gym                 Training                          [Load draft] [New Run]
[ + New Run ]                Experiment ⓘ             Run name ⓘ               [Save draft]
Overview                     [MBPP Adaptation Study]   [SFT · LoRA r16 · Seed 42] Auto
LIBRARY                      Model → Data → Training → Compute → Review
 Models / Datasets
 Checkpoints                 Starting weights · pinned base
PREPARATION                  [Full] [Spectrum] [Random control] [LoRA adapters ✓] …
 Model Analysis / Selections
WORKSPACE
 Training / Evaluation
 Live runs
EXPERIMENTS
 Experiments / Compare
 Experiment Explorer
RECENT …
```

Use a single compact modal, not a new page. Default to scratch. Show the conditional source picker only when needed. Example names are synthetic.

```text
New training run                                        [×]
Experiment ⓘ
[ Select existing or type a new name                    ▾ ]
Groups related runs. You can change this in Training.

Starting point
(●) Start from scratch      Default settings
( ) Load saved draft        Resume editing a saved draft
( ) Duplicate existing run  Copy settings, not weights

No job will start.                    [Cancel] [Continue →]
```

```text
Load saved draft                          Duplicate existing run
[Search drafts…                  ▾]        [Search training runs…           ▾]
 MBPP · Spectrum 25% · Quick · 91af         MBPP · Full SFT · succeeded · b172
 MBPP · LoRA r8      · Quick · 7fd2         MBPP · LoRA r8  · succeeded · f356
Next save updates this draft.             New copy · choose fresh outputs.
[Cancel] [Continue →]                     [Cancel] [Continue →]

Empty: No saved drafts here. [Start from scratch]
Error: Could not load training runs. [Retry] [Cancel]
Invalid: Enter an experiment name.                  [Continue disabled]
```

```text
Unsaved training changes                         Mobile · Menu → + New Run
Replace the current draft?                       New training run       [×]
Unsaved edits will be lost.                      Experiment [           ▾]
[Keep editing] [Discard edits and continue]      Starting point
                                                 ( ) Start from scratch
                                                 ( ) Load saved draft
                                                 (●) Duplicate existing run
                                                 [Choose training run   ▾]
                                                 [Cancel] [Continue →]
```

Keep editing returns to the untouched workspace or originating page. Saving remains explicit through Training. Use existing theme tokens, primary mint action, distinct destructive styling and InfoHint on Experiment. Keep the dialog scrollable with reachable actions. Close the mobile drawer before opening it; restore focus to Menu on dismissal or to the invoking desktop button. On success focus the Model heading. Support keyboard radio navigation, visible focus, Escape, labelled fields, announced errors, reduced motion and both themes.

## State and contracts

```mermaid
flowchart TD
  A[Sidebar or Training shortcut] --> B[Temporary dialog state]
  B --> C{Starting point}
  C --> D[Fresh template]
  C --> E[Saved draft and generation]
  C --> F[Duplicate original inputs]
  D --> G[Validate source and group]
  E --> G
  F --> G
  G -->|invalid| B
  G -->|ready| H{Unsaved changes?}
  H -->|yes| I[Confirm discard]
  I -->|keep| J[Preserve current work]
  B -->|cancel| J
  I -->|discard| K[Replace editor once]
  H -->|no| K
  K --> L[Training / Model]
```

- **Scratch:** reuse freshRecipe with the local Smoke defaults, no saved identity, automatic run name and the chosen experiment. Do not inherit the previous editor's model, mask, adapter, output or quote.
- **Load:** reuse GET /api/drafts for the active output root. Restore profile, recipe, manual/automatic naming, ID and generation. Show the draft's group and explain that saving updates this draft. Require deliberate confirmation of a different group before applying it; never silently move a draft. Preserve normal stale-generation rejection.
- **Duplicate:** list training sources from existing history, excluding probes, preparation and evaluation. Disambiguate by group, label, profile, status and short ID; use full IDs internally. Use POST /api/duplicate/{key} on Continue. Keep the returned copied_from, copy label, profile, strategy and cleared destinations. Treat the copy as unsaved, never as the original draft. Do not resume weights or create a repository.
- **Experiment:** reuse existing group suggestions and validation. Default to the source group when available unless the user explicitly chose another; distinguish a typed override from a previous source default. Do not filter out sources from other groups. Keep naming editable in Training. A missing source, invalid name or unresolved request blocks Continue. Failed suggestion loading still allows typing.
- **Replacement:** stage inputs outside the live editor. Resolve and validate before asking to discard, including pending raw YAML. Recheck the active root, editor version and source before applying. Ignore stale results after close, source change or navigation. Prevent double submissions and races with a pending draft save. On failure leave the old draft, review and page untouched. On success clear obsolete approvals and validation, reset the step once and use the existing draft loader. Do not reset merely by clicking Training.
- **Scope:** no second builder, new persistence service, CLI changes, campaign management, new methods or automatic compute. Existing promotion and checkpoint continuation remain separate. No job launch, repository creation, model download or draft write from the dialog.

## Proposed folder structure

```text
dashboard/src/
  app/
    Navigation.tsx                 shared desktop/mobile trigger
    AppShell.tsx                   dialog host and guarded editor handoff
  features/
    Workspace.tsx                  reuse draft and duplicate actions
    experiments/useExperimentDraft.ts  existing replacement and invalidation
    training/
      TrainingWorkspace.tsx        same shortcut; retain Load draft
      identity/runNaming.ts        reuse freshRecipe and automatic labels
      newRun/
        useNewRun.ts                guard pending requests and replacement consent
        newRun.css                  responsive modal and sidebar action
        NewRunDialog.tsx           source choices, group, feedback, focus
        newRunSource.ts            typed source resolution and draft defaults
        NewRunDialog.test.tsx      interactions and recovery
        newRunSource.test.ts       identity, defaults and copy invariants
    experiments/setup.test.tsx     shell navigation and draft integration
```

Share the draft schema and transport with Workspace; extract into a small feature module if necessary. Scope draft query keys and invalidation to the output root. Use existing API contracts and server validation. Keep the navigation component unaware of recipes and network requests.

## Implementation and verification checklist

- [x] Confirm action names against current history fixtures and reuse group validation, draft contracts and duplication semantics.
- [x] Implement and unit-test the three source paths, group precedence, automatic labels, output resets, stale sources and saved generation handling.
- [x] Add the shared trigger and accessible dialog, conditional pickers, empty/loading/error states and mobile focus handling.
- [x] Connect one guarded handoff to Training. Cover cancel, native dismissal, unsaved YAML, save in progress, late replies and rapid double clicks.
- [x] Test that navigation preserves current work, duplication never overwrites the source, loading updates only the selected draft and Continue never issues launch, save or Hub mutations.
- [x] Run make web and make check with offline fixtures. Record commands, results and limitations here before requesting acceptance.

- [ ] Confirm native focus restoration, output-root switching and review invalidation in a real browser.

## Manual acceptance

1. From Overview and a run detail page, open + New Run. Type a new experiment, choose scratch and continue. Expect Model, local Smoke and automatic naming, with no run in history.
2. Change a setting, navigate away and return via Training. Expect the same edit. Try New Run and cancel replacement. Verify the draft survives, including raw YAML. Save via Training before continuing.
3. Load that draft. Confirm its group, profile and settings; save a change and check that only that draft updates. Repeat with a missing source and verify recovery.
4. Duplicate a fixture training run into the same group, then another group. Verify copy provenance, separate identity, fresh destinations and no reused approval. Inspect Full, Spectrum, matched random and LoRA settings. Stop before submission.
5. Repeat via mobile Menu and keyboard in light, dark and System themes. Verify focus, readable errors, empty lists and dismissal. Confirm no jobs or external writes.

**Open questions:** none blocking. **Evidence:** `make check` passed (312 tests, offline lock, lint and types); `make web` passed (67 tests, type check and production build). DOM tests simulate native dialog behavior. No live jobs, external writes or manual browser acceptance. **Human acceptance:** pending. After explicit acceptance, add the entry flow to the [MBPP dashboard how-to](../handbook/mbpp-sft.md) and link it here.
