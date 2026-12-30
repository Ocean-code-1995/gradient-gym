# Checkpoint 1.2.9 · PR 02 — Objectives and adaptation strategies

**Implemented · manual acceptance pending.** [Roadmap](../README.md#checkpoint-129--guided-training-workspace) · [Architecture and folder map](../../architecture.md#guided-training-workspace) · [Design system](../dashboard-ui.plan.md#design-system)

After [Training shell and navigation](01-training-shell.plan.md) → [Model, Spectrum and data](03-model-and-data.plan.md)

**Final review:** Open a selection chooser for non-full strategies. Until a verified mask is picked, do not commit an incomplete strategy to YAML or permit review.

## Before → after

Today **SFT selection** mixes full weights with saved masks. Choosing an experiment name like “mbpp-spectrum” does not change training. Show what the model learns separately from which weights change.

## Objective and strategy · illustrative

```text
Training                                                  [Load draft] [+ New run]
[Supervised Fine-Tuning]       DPO · planned       GRPO · planned
 Learn from demonstration traces.                              ⓘ

Adaptation strategy
┌ Full fine-tuning ─────┐  ┌ Spectrum ───────────┐  ┌ LoRA · planned ─────┐
│ All parameters        │  │ Selected matrices   │  │ Low-rank adapters   │
│ 100%                  │  │ ● Selected          │  │ Unavailable         │
└───────────────────────┘  └─────────────────────┘  └────────────────────┘
Other strategies: [Random control] [Manual selection]
Choose a saved Spectrum selection or create one.              [Continue →]
```

Only SFT runs today. Use objective navigation and a radio group for adaptation. Do not put DPO beside LoRA or generate one form per cross-product. A future DPO tab would ask for preference pairs and a reference; a future LoRA panel could ask for rank, alpha, dropout and target projections. Neither creates recipe fields in this PR.

## Files and contracts

Add `features/training/strategies/StrategySelector.tsx` and `hooks/useTrainingCapabilities.ts`. Reuse the preview from `pipeline/builder.py`, method registry, loss compatibility and saved policy contracts. If structured choices are missing, extend the versioned preview, Python tests and Zod parser together. Never split display strings into eligibility rules.

## Implementation checklist

- [x] 1. Represent method, objective/loss and adaptation independently. Present compatible capabilities with reasons for unavailable choices. Do not submit disabled methods via keyboard, URL or YAML.
- [x] 2. Map full weights to the existing full strategy. For saved selections read policy.strategy, not label or checkpoint text: Spectrum, random, block range and custom. Preserve saved full masks and IDs on restore.
- [x] 3. Selecting Spectrum without a mask is a temporary UI intent, not a valid full-weight fallback. Block review and misleading saves until resolved or cancelled. Reuse the current selection picker until PR 03.
- [x] 4. Make promotion and restored YAML choose the correct controls automatically. Confirm clearing a mask, invalidate prior reviews and retain compatible data and optimizer edits. Cancel leaves the previous recipe intact.
- [x] 5. Use InfoHint and accessible selection states, not color alone. Preserve one editable draft; no new CLI method or pipeline chaining.

## Verification and handoff

- [ ] **Automated:** Cover full, saved Spectrum, random, custom and malformed policy examples. Test a misleading name, missing mask, incompatible continuation and keyboard selection. Validate capability response versions. Run `make web` and `make check` with synthetic fixtures and mocked provider calls.
- [ ] **Manual:** Name a full run mbpp-spectrum: it must still say Full. Pick Spectrum without a selection and verify the blocker; restore a random control and verify it is not labeled Spectrum. Do not create Hub resources, download weights or submit real jobs.
- **Open question:** Show planned objectives or hide them? Default to quiet noninteractive previews; never advertise runtime support.
- **Evidence:** Not run. Record results and limitations here before requesting acceptance. After acceptance, document objective and adaptation choices in `docs/handbook/training-workspace.md`.
