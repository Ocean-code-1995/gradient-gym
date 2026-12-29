# Checkpoint 1.2.6 · PR 03 — Named selections and Spectrum handoff

**Implementation · [PR #46](https://github.com/Ocean-code-1995/gradient-gym/pull/46) · manual acceptance pending.** [Roadmap](../README.md#checkpoint-126--unified-experiment-workflows) · [Architecture](../../architecture.md#unified-experiment-workflows) · [UI conventions](../dashboard-ui.plan.md#design-system)

Previous: [Model library and Hub acquisition](02-model-library.plan.md) · Next: [One capability-driven training builder](04-training-builder.plan.md)

## Problem and outcome

Before: save a hash, leave analysis and find a short ID in New experiment. After: name a reusable mask, optionally match a random control, then open a populated draft. **A selection is not a model.** No weights change or get copied.

## Analysis and handoff

```mermaid
flowchart TD
  Model[Qwen3-1.7B at pinned revision] --> Scan[Spectrum analysis]
  Scan --> Ranked[Top 25% per family]
  Ranked --> Matched[Matched random seed 42]
  Scan --> Range[Last 8 blocks]
  Ranked --> Custom[Custom attention edits]
  Ranked --> Save[Named selections]
  Matched --> Save
  Range --> Save
  Custom --> Save
  Save --> Promote[Promote to training]
  Promote --> Draft[Prefilled draft only]
```

```text
Models / Qwen3-1.7B / Spectrum                     [Change model]
1.72B · 28 blocks · 196 projections · 70d244cc86cc… · Cached
Strategy [Spectrum ▾] ⓘ      Top per family [━━━━●━━━━━━] 25%
[x] Include embeddings and language model head
663.5M trainable (38.6%) · 1.06B frozen · 49 / 196 projections

Colour [Rank ▾] [SNR] [Selection]       ✓ selected
Block      Q    K    V    O    Gate   Up   Down
    0      ░    ▓    ▒    █     ▓     ░     ▒
    1      █    ▒    ░    ▓     ▒     █     ░
    2      ▓    █    ▒    ░     █     ▒     ▓
    …             illustrative intensity only
[Edit matrices] [Undo] [Redo] [Reset]   [Save selection] [Promote to training →]
ⓘ Opens a training draft. No job starts.
```

```text
Save parameter selection                                      ×
Name        [Spectrum Top 25% + Embeddings                     ]
Description [Initial parameter-efficiency experiment          ]
Model Qwen3-1.7B · Spectrum · 663,486,464 parameters · 49 / 196
Fingerprint 8af613be… [Copy]
[ ] Also generate a matched random control    Seed [42]
                                      [Cancel] [Save selection]

Saved selections                                     [+ Create]
Name                          Model        Trainable    Strategy
Spectrum Top 25% + Embeddings Qwen3-1.7B    38.6%        Spectrum
Random · Matched to Spectrum  Qwen3-1.7B    38.6%        Random · 42
Last 8 Blocks                 Qwen3-1.7B    calculated   Block range
Custom Attention              Qwen3-1.7B    calculated   Custom
[Inspect] [Visualize] [Duplicate and edit] [Match control]
[Promote to training] [Archive]
```

## Promotion from an unsaved selection

```text
Name selection before promoting                           ×
Name [Spectrum Top 25% + Embeddings                        ]
Qwen3-1.7B · 70d244cc86cc… · 49 / 196 projections
[ ] Also generate matched control · Seed [42]
                     [Cancel] [Save and promote to training →]
```

**Save selection** stays in analysis. **Promote to training** opens [the builder](04-training-builder.plan.md) with the named selection. For new or edited masks, require a name and successful save first. Reuse a saved unchanged mask without a duplicate write. Generating a control never changes which selection is promoted. To promote the control, select it explicitly. Promotion is a navigation action, not a permanent status or approval.

## Contract and scope

Use [existing policies](../../../src/gradient_gym/selection/policies.py) and [editor](../../../dashboard/src/features/useEditor.tsx). The example takes seven of 28 projections in each of seven families. Tied embeddings count once. Preview counts come from inventory, not percentages hard-coded in React. Keep display metadata in a separate root-scoped record keyed by immutable selection ID. Distinguish selection ID (policy and provenance) from mask fingerprint (effective tensors). Same mask does not imply the same experiment.

No new scorer, arbitrary architecture support, deletion or training. A matched control may overlap its parent; report exact overlap and flag an identical mask.

## Implementation and acceptance

- [ ] Accept the library reference, verify model/revision, show Analyze with Spectrum or Open analysis and explain missing local weights. Preserve scan identity on reload. Confirm before discarding edits.
- [ ] Add optional name, description and archive state; fall back to strategy, budget and short ID for existing selections. Editing tensors creates a new version with parent and explicit differences; never relabel overrides as pure Spectrum.
- [ ] Generate the optional control from the final saved mask. Preserve fixed tensors, family and size strata, seed and target ID. Name it ‘Random · Matched to Spectrum Top 25% · Seed 42’. If matching fails keep the first save and offer retry without duplication.
- [ ] Add selection library actions. Archive only affects new choices; retain references and allow restoration. Use the same Promote to training action in both views.
- [ ] Resolve the selected ID in the current root; pass its verified model, revision and selection to a draft. Check before replacing dirty work. Cancel or failed save stays in context with edits intact. Recheck availability after local deletion; offer explicit recovery, never auto-download or substitute full SFT.
- [ ] **Automated:** Cover saved and unsaved promotion, cancellation, stale responses, missing weights and promoting each control independently. Assert no quote, approval, submission or training on promotion.
- [ ] **Automated:** Run make check and make web. Test naming without hash changes, same-name IDs, old unnamed masks, deterministic controls, mismatched revisions, corrupt scans, failed second save and double click.
- [ ] **Manual:** On a synthetic scan select 25%, toggle embeddings, restore, save both masks and compare actual counts. Edit one projection and save separately. Click Promote to training on the ranked mask: expect its pinned revision, not the random or edited mask, with no dispatch.

**Open question:** Allow multiple aliases per selection? Start with one mutable display name per root and immutable run-time snapshots.

**Evidence:** Offline `make check` and `make web` passed. Named selections, matched controls and draft-only promotion. Unchecked items are acceptance criteria, not claims of coverage. No paid work or publication. After explicit acceptance: `docs/handbook/named-selections.md`.
