# Checkpoint 1.2.9 · PR 04 — Training settings and draft actions

**In progress · implementation authorized.** [Roadmap](../README.md#checkpoint-129--guided-training-workspace) · [Architecture and folder map](../../architecture.md#guided-training-workspace) · [Design system](../dashboard-ui.plan.md#design-system)

After [Model, Spectrum and data](03-model-and-data.plan.md) → [Compute and private destinations](05-compute-and-storage.plan.md)

**Final review:** Track persisted recipe/profile independently of the local edit epoch. Keep one visible save action.

## Before → after

Today Save draft is above the entire builder. After scrolling, users cannot see it or tell whether edits were saved. Keep one action bar visible on every training step. A saved draft is not a submitted run.

## Settings and persistent actions · illustrative

```text
✓ Model   ✓ Data   [3 Training]   4 Compute   5 Review
Experiment [mbpp-spectrum ▾]    Run [SFT · Spectrum 25% · Seed 42]
Tags [mbpp, spectrum]           Training seed [42] ⓘ
Output label [qwen3-0.6b-mbpp-sft-spectrum25] [Regenerate]
Names the checkpoint only; does not choose weights or create a repository.

Profile [Smoke · simulated] [Quick] [Development]        RUN SUMMARY
Optimizer [AdamW ▾]   Learning rate [0.00001]           SFT · Spectrum
Microbatch [1]        Accumulation [16]                 44.6% trainable
Effective batch 16 · 10 updates · validation every 2 updates
▸ Advanced settings & YAML     [Compare course reference]
─────────────────────────────────────────────────────────────────────
● Unsaved changes     [Save draft]              [← Back] [Compute →]
```

## Files and contracts

Add `features/training/steps/TrainingStep.tsx`, `TrainingSummary.tsx` and `TrainingActions.tsx`. Adapt `experiments/useExperimentDraft.ts`, `OutputLabel.tsx`, `BuilderSummary.tsx` and the existing DraftBar in `Workspace.tsx`. Extract a save hook only if needed; never mount two Save handlers.

## Implementation checklist

- [ ] 1. Move identity, presets, optimizer and schedule controls into step 3. Keep seed roles separate, suggestions optional, manual labels stable and the private repository independent of the label.
- [ ] 2. Use backend effective profiles for batch and validation cadence. Explain that Quick does not change the model. Confirm the course-reference reset and list affected fields before replacing inputs.
- [ ] 3. Track the last saved normalized recipe and profile separately from the client edit epoch and server draft generation. The existing dirty flag alone cannot represent saving. Show Unsaved, Saving, Saved version N, conflict and retry states.
- [ ] 4. Bind save responses to root, draft ID and edit snapshot. A late save cannot overwrite newer edits, mark them saved or replace another draft. Retain original-copy differences and conflict recovery.
- [ ] 5. Keep raw YAML separate until validated. Block saving or launching stale normalized inputs. Allow explicit discard. Preserve validated YAML on round trips; no secrets, transient approval or UI-only intent in saved drafts.
- [ ] 6. Make the footer sticky with content clearance, live status, focus visibility and one Save action. Collapse the summary on small screens. Preserve local inspect/prepare and review actions while steps migrate.

## Verification and handoff

- [ ] **Automated:** Test edits during save, duplicate clicks, stale YAML, load while saving, conflicts, profile changes, preset cancellation, label regeneration, one footer and restore without approval. Run `make web` and `make check` with synthetic fixtures and mocked provider calls.
- [ ] **Manual:** Scroll to the bottom at phone width, save and reload a Quick draft. Check the exact selection, label, seed and profile. Edit again and verify Unsaved changes without leaving the step. Do not create Hub resources, download weights or submit real jobs.
- **Open question:** Autosave? Keep explicit versioned saves in this checkpoint.
- **Evidence:** Not run. Record results and limitations here before requesting acceptance. After acceptance, document saving, restoring and editing YAML in `docs/handbook/training-workspace.md`.
