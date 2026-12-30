# Checkpoint 1.2.11 — Experiment identity and intelligent naming

**Awaiting manual acceptance.** [Roadmap](README.md#checkpoint-1211--experiment-identity-and-intelligent-naming) · [Architecture](../architecture.md#training-identity-header) · [Original identity contract](unified-workflows/01-experiment-identity.plan.md) · [Guided workspace](guided-training/04-settings-and-drafts.plan.md) · [Design system](dashboard-ui.plan.md#design-system)

## Problem and outcome

Before: the page says “Training”. New run inherits `mbpp-full-sft`, even when the user promotes a Spectrum mask. Experiment and run names are buried with tags and seed in Step 3. The suggestion button copies a fixed string.

After: choose or type an experiment in a persistent header before, during or after configuring the model. Promoting a 25% Spectrum selection suggests **SFT · Spectrum 25% · Seed 42**. Changing the training seed to 123 updates the suggestion unless the user has typed a name. The same identity appears in review and history.

This extends 1.2.9 independently of the [1.2.10 split editor](dataset-split-editor.plan.md). No new wizard step, naming service, group database, checkpoint renaming, historical migration, training method or provider.

## Wireframes

### New run · no implicit experiment

```text
Training                                      [Load draft]  [+ New run]

Experiment ⓘ                          Run name ⓘ              Automatic
[Select or create experiment     ▾]   [SFT · Full · Seed 42          ✎]
Choose a group before saving or reviewing.           [Use suggested name]

[1 Model]    2 Data    3 Training    4 Compute    5 Review
...
[Save draft]  Unsaved changes                              [Next: Data]
```

Keep the page heading stable. Place the same labeled controls directly above the stepper across configuration steps, not a second sticky toolbar. Show the actual computed suggestion, not placeholder-only text. Disable “Use suggested name” when automatic. Keep one save action and one live status in the existing sticky footer.

### Choose a group · selected Spectrum mask

```text
Training                                      [Load draft]  [+ New run]
Experiment                            Run name                Automatic
[mbpp-parameter                 ▾]    [SFT · Spectrum 25% · Seed 42  ✎]
│ mbpp-parameter-efficiency      │
│ Use new name “mbpp-parameter”  │
└────────────────────────────────┘
✓ Model    [2 Data]    3 Training    4 Compute    5 Review
```

Offer distinct existing names from the active output root. Typing a new name does not reserve a group. Show loading, empty and unavailable states; manual entry still works without history. Do not replace typed text when history refreshes.

### Manual override · Training settings

```text
Experiment                            Run name                   Manual
[mbpp-parameter-efficiency       ▾]   [Small model ablation          ✎]
Suggested: SFT · Spectrum 25% · Seed 123             [Use suggested name]
✓ Model     ✓ Data    [3 Training]    4 Compute    5 Review

Tags [spectrum, sft             ]     Training seed [123]
Checkpoint name [qwen3-0.6b-mbpp-sft-spectrum25        ] [Regenerate]
Names the output model only. The private repository is set in Compute.
...
[Save draft]  Unsaved changes                  [Back]  [Next: Compute]
```

### Review · read-only snapshot

```text
Training / Review                                       [Edit identity]
mbpp-parameter-efficiency / Small model ablation
SFT · Spectrum 25% · Seed 123                 Tags: spectrum, sft
Output: qwen3-0.6b-mbpp-sft-spectrum25
...
[Back]                                      [Submit training job · paid]
```

Use the existing stage-specific confirmation. “Edit identity” discards the quote, returns to configuration and focuses the relevant header field. No edits in place on an approved snapshot.

### Narrow layout · missing group

```text
Training           [Load draft] [+ New run]
Experiment ⓘ
[Select or create experiment           ▾]
Choose or type an experiment name.
Run name ⓘ                      Automatic
[SFT · Spectrum 25% · Seed 42           ]
[Use suggested name]
1 Model   2 Data   3 Training   4 Compute
5 Review
...
[Save draft]  Unsaved changes       [Next]
```

Stack fields, wrap long labels and preserve the full accessible value. Use shared InfoHint for “Groups related runs” and “Labels this execution”. Provide visible focus, keyboard selection, Enter to accept and Escape to dismiss without submitting. Do not use color alone to convey mode or errors.

## Naming and persistence contract

| Input | Suggested run name | Availability |
|---|---|---|
| Full weights | SFT · Full · Seed 42 | Current |
| Spectrum, top 25% | SFT · Spectrum 25% · Seed 42 | Current |
| Matched random mask | SFT · Random control · Seed 42 | Current |
| Block range / custom | SFT · Block range · Seed 42 / SFT · Custom · Seed 42 | Current |
| LoRA, rank 16 | SFT · LoRA r16 · Seed 42 | Future example only |
| DPO, full weights | DPO · Full · Seed 42 | Future example only |

- **Group:** bind to `experiment.name`. Fresh dashboard drafts and confirmed New run start unassigned. Do not erase a real group named `mbpp-full-sft` on restore or modify the CLI template. Allow step navigation while unnamed, but block save, review and submission. Never substitute a hidden group or persist placeholder text. Keep unfinished text local if a normalized recipe is required; include it in dirty tracking and discard prompts.
- **Automatic:** keep `experiment.run_name = null` in editable dashboard drafts and draft YAML. Derive the display from the registered method, actual selection policy and training seed. Use policy percentage, not trainable share (25% can mean 44.6%). Split and selection seeds, group text, tags and provider do not drive the name. A malformed or unresolved mask must never read “Full”.
- **Manual:** typing a nonblank value persists that literal, even when identical to the suggestion. Preserve it across steps, strategy changes, promotion, seed edits and restore. Explicit “Use suggested name” or clearing and committing an empty field returns to automatic. Keep temporary input text while typing. Do not infer mode from string equality.
- **Handoff:** resolve automatic names on an immutable copy for dashboard training review, local launch, HF training request and runnable YAML/CLI export. Use the same reviewed request at dispatch. Do not write the suggestion back to the draft. Distinguish draft YAML (null means automatic in this editor) from standalone CLI YAML (omission/null retains the existing action fallback). Leave probes, preparation, evaluation and child-action labels independent.
- **Restore and reuse:** legacy null drafts enter automatic mode; existing explicit labels, including copy and continuation labels, remain manual. Do not change draft ID, generation, lineage or root. A restored group remains selected. A promoted mask preserves an existing group and updates only an automatic label. Confirm before discarding edits. Invalid raw YAML must be resolved or discarded before header edits or launch.
- **Identity safety:** use existing Python [slug validation](../../src/gradient_gym/artifacts/layout.py) and [writer](../../src/gradient_gym/artifacts/writer.py) checks. Surface invalid paths or colliding group slugs at the field; never silently merge groups. Check known conflicts before paid review and retain final writer validation. Repeated run labels are valid; show short IDs in history. Labels never determine compatibility, checkpoint paths, model selection or Hub destinations.

Example group (illustrative; LoRA is not executable):

```text
mbpp-parameter-efficiency
├── SFT · Full · Seed 42
├── SFT · Spectrum 25% · Seed 42
├── SFT · Random control · Seed 42
├── SFT · Spectrum 25% · Seed 123
└── SFT · LoRA r16 · Seed 42  (future)
```

## Folder structure and ownership

```text
dashboard/src/
├── app/AppShell.tsx                    fresh vs restored entry, root, focus
└── features/
    ├── training/
    │   ├── TrainingWorkspace.tsx       persistent header slot
    │   ├── identity/
    │   │   ├── ExperimentIdentityHeader.tsx
    │   │   ├── runNaming.ts           pure suggestion and snapshot helpers
    │   │   ├── runNaming.test.ts
    │   │   └── ExperimentIdentityHeader.test.tsx
    │   └── steps/
    │       ├── TrainingStep.tsx        tags, training seed, checkpoint label
    │       ├── ComputeStep.tsx         resolved training request
    │       └── ReviewStep.tsx          reviewed identity and Edit link
    ├── experiments/
    │   ├── useExperimentDraft.ts       single edit epoch, dirty and YAML state
    │   ├── ExperimentSetup.tsx         compose draft, controls and export
    │   ├── LocalReview.tsx             local approval snapshot
    │   ├── OutputLabel.tsx             independent checkpoint naming
    │   └── setup.test.tsx              cross-step workflow coverage
    ├── Storage.tsx                     remove duplicate identity fields
    └── Workspace.tsx                   draft list, versions and save status
```

Reuse validated history, existing versioned [draft storage](../../src/gradient_gym/pipeline/drafts.py) and Zod recipe contracts. Read selection policy through the validated selection parser. No second recipe store or persisted UI mode. Keep input state above step mounts. Do not create files solely to match the sketch.

## Ordered implementation checklist

- [x] 1. Trace fresh, promoted, restored, duplicated, continued and YAML entry paths. Test unassigned names independently of template defaults. Preserve dirty checks, root isolation and conflict recovery.
- [x] 2. Add pure naming and snapshot helpers. Cover all supported strategies, explicit overrides, invalid selections, seed changes and action fallback. Keep checkpoint and destination naming independent.
- [x] 3. Extract the header from Step 3. Reuse root-scoped history and InfoHint, keep tags and seed in Training, and remove duplicate controls. Wire accessible errors and suggestion reset.
- [x] 4. Connect save/restore, history, YAML and exports. A late save or history response cannot overwrite the current identity. Display the effective label in saved-draft lists without materializing it in storage.
- [x] 5. Integrate local and remote review. Invalidate stale approvals and late responses after edits. Verify the reviewed identity equals the submitted identity, and preserve pending-attempt protections.
- [ ] 6. Run offline checks, record evidence and limitations, then request hands-on acceptance before handbook conversion.

## Verification and acceptance

**Automated checks:** Run `make web` and `make check`. Include keyboard and narrow-layout rendering tests, root changes, duplicate labels with distinct IDs, collision handling, blank/whitespace inputs, manual text equal to a suggestion, YAML round trips and late saves. Mock remote calls; assert typing, selecting, restoring and editing never create repos or submit jobs.

**Manual · pending:**

- [ ] Start New run. Confirm no inherited group, select an existing group or enter a new one, and navigate Model → Compute without losing either field.
- [ ] Promote Spectrum 25%, change training seed 42 → 123, then override the name and switch to random. Only automatic names follow the strategy. Reset to suggested and verify the random label.
- [ ] Save and restore both modes. Confirm tags, seed, mask, checkpoint label and private destination are intact. Inspect a copy and a continuation without modifying their source.
- [ ] With mocked local and HF reviews, edit identity and require a fresh review. Compare the resolved export, reviewed label and fake dispatch. Stop before any real submission.
- [ ] Check keyboard-only use, mobile widths, long names, light/dark/system themes, reduced motion and footer clearance.

**Resolved:** Builder, draft persistence, local preview and remote review now reuse the writer’s read-only identity check. The writer rechecks under its lock.

**Evidence:** Offline `make check` (306 Python tests) and `make web` (57 dashboard tests, type checks and build) passed. No live services, GPU, browser layout or manual accessibility checks. After acceptance, update `docs/handbook/experiment-identity.md` and the [handbook index](../handbook/README.md).
