# Checkpoint 1.2.9 · PR 01 — Training shell and navigation

**Implemented · manual acceptance pending.** [Roadmap](../README.md#checkpoint-129--guided-training-workspace) · [Architecture and folder map](../../architecture.md#guided-training-workspace) · [Design system](../dashboard-ui.plan.md#design-system)

Baseline: [private destinations](../hf-credentials-and-provisioning.plan.md) → [Objectives and adaptation strategies](02-objectives-and-strategies.plan.md)

**Final review:** Keep the existing form usable inside the shell until each section moves. Evaluation lists successful candidate runs and links to run detail only.

## Before → after

Today the primary **Run builder** action opens a long form. A user returning from Selections can mistake opening the builder for starting over. Make **Training** a stable destination: returning resumes the draft; only **New run** asks to replace it.

## Workspace shell · illustrative

```text
Gradient Gym          Training                         [Load draft] [+ New run]
Overview              Supervised Fine-Tuning
LIBRARY               Model > Data > Training > Compute > Review
 Models
 Datasets             Current section                RUN SUMMARY
 Checkpoints          ───────────────────            SFT · Spectrum
PREPARATION           Existing controls              Qwen3-0.6B
 Model Analysis                                      Draft · no job submitted
 Selections
WORKSPACE
▸Training             [Save draft]                         [Back] [Next →]
 Evaluation
 Live runs
EXPERIMENTS
 Experiments · Explore · Compare
RECENT
 mbpp-spectrum
```

This is the target shell, not permission to ship empty routes. Start with existing controls as one working body. As PRs land, expose only navigable sections, with an overview of unfinished steps. Steps are links/buttons in an ordered navigation list, not objective tabs. On narrow screens use the existing drawer, current step and an expandable summary.

## Files and limits

`dashboard/src/app/{Navigation,AppShell}.tsx` owns routing. Add `features/training/{TrainingWorkspace,TrainingNavigation}.tsx` and `hooks/useTrainingNavigation.ts` beneath that feature. Keep the current draft hook above step mounts. No new router, new evaluation engine or changes to saved recipes.

## Implementation checklist

- [x] 1. Give Training an explicit hash and keep the empty hash working. Resolve known pages before run IDs; preserve root query parameters, old links, browser history and direct run detail.
- [x] 2. Group library, preparation, workspace, experiments and recent items. Keep Experiments and Explorer reachable as distinct views. Evaluation links to the existing eligible checkpoint/run workflow with an empty state, never an immediate evaluation.
- [x] 3. Route promotion, duplicate, restore and verified continuation to this same shell. Keep pending-attempt recovery visible. Do not reset a draft on normal navigation; require a decision before discarding edited inputs.
- [x] 4. Integrate the current builder once. Provide a stable summary/action slot and one heading per step. Keep local review, paid confirmations and Save draft working throughout migration.
- [x] 5. Set current-page and current-step semantics, keyboard focus on heading changes, drawer focus return and visible blocked-step reasons. Keep the step out of the recipe.

## Verification and handoff

- [ ] **Automated:** Extend AppShell/navigation tests for default, Training, run IDs, legacy links, custom root, Back/Forward, drawer and cancelled replacement. Assert no provider mutation on navigation. Run `make web` and `make check` with synthetic fixtures and mocked provider calls.
- [ ] **Manual:** Open a saved draft, visit Selections and return; the same model and selection remain. Navigate by keyboard and phone-sized drawer, then open a recent run. Do not create Hub resources, download weights or submit real jobs.
- **Open question:** Consolidate Experiments and Explorer later? Keep both views addressable until their different operations are mapped.
- **Evidence:** Not run. Record results and limitations here before requesting acceptance. After acceptance, document navigation and restoring a draft in `docs/handbook/training-workspace.md`.
