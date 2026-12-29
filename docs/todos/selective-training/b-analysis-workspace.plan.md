# Checkpoint 1.2.5b · Interactive model analysis workspace

**Offline implementation · manual acceptance pending.** [Roadmap and shared checks](../README.md#checkpoint-125--model-analysis-and-selective-training) · [Architecture](../../architecture.md#model-analysis-and-selective-training-proposed)

**Problem.** A percentage alone hides which matrices will train. From [a saved scan](a-model-analysis.plan.md), compare family ranks, inspect cutoffs and see the real parameter count before creating a draft. The preview uses the same backend resolver as [plan C](c-selection-controls.plan.md); build the minimal deterministic Spectrum preview here, then extend it there. No duplicate selection algorithm in React.

## Navigation and heatmap

All scores, masks and run labels below are illustrative. Use the [dashboard design system](../dashboard-ui.plan.md#design-system). Keep model-specific analysis out of the general comparison view.

```text
Gradient Gym                 Model Analysis / Spectrum
+ New Experiment             Qwen/Qwen3-1.7B · revision 70d244…  [Run Analysis]
Experiment Explorer          [Saved analysis ▾]   [Method: Spectrum ▾]  ⓘ
Model Analysis
Compare Experiments          [SNR score] [Family rank ✓] [Trainable mask]

                                 Attention            MLP
                         Block   Q   K   V   O     Gate  Up  Down
                           00    ░   ▒   ░   ░       ▒   ░    ░
                           01    ▒   ░   ▒   ▒       ░   ▓    ▒
                           02    ░   ▓   ▒   ░       ▒   ▒    ░
                           03    █   ▒   ▓   █       ░   ░    ▒
                           04    ▒   ░   ░   ▒       ▓   ▒    ░
                           05    ░   ▒   █   ▓       ▒   ░    ▓
                           06    ▓   ░   ▒   ░       █   ▒    ▒
                           07    ▒   ▓   ░   ▒       ░   █    ░
                           …                        …
                           27    █   ▓   ▒   █       ▓   ▒    █
                         ░ Low   ▒ Medium   ▓ High   █ Highest   — unavailable

Focus / tap: Block 03 · Query projection
self_attn.q_proj     2048 × 2048     4,194,304 parameters
SNR 0.0842           Rank 3 / 28     ✓ Selected for training
```

Default to family-relative rank (muted to teal), not a global ranking across different shapes. Label raw score mode and show explicit selected/frozen markers. Derive axes from the inventory. Can users see whether selected matrices cluster early, late or across blocks? A cluster alone is not a recommendation.

## Ranked scores and budget

```text
SNR ranking                                      [q_proj ▾]
0.12 │ ●
0.10 │   ● ●
0.08 │       ● ●
0.06 │           ● ● │
0.04 │               │ ● ● ● ●
0.02 │               │         ● ● ● … ●
     └───────────────┴────────────────────
       1           7                   28   family rank
        selected     │ frozen

Top per family     10% ───● 25% ───── 50% ───── 100%  [25 %]
Embeddings & LM head  [On] ⓘ   Shared weight counted once

Trainable 663.5M        Frozen 1.057B        Total 1.721B
███████████████░░░░░░░░░░░░░░░░░░░░░░░░  38.6% / 61.4%
Projection matrices 49/196   Shared embedding 1/1   Blocks [computed]

Family          Eligible   Selected    Trainable parameters
Embedding           —          1       ████████████████████████ 311.2M
gate_proj          28          7       ███████                   88.1M
up_proj            28          7       ███████                   88.1M
down_proj          28          7       ███████                   88.1M
q_proj             28          7       ██                        29.4M
o_proj             28          7       ██                        29.4M
k_proj             28          7       █                         14.7M
v_proj             28          7       █                         14.7M
Totals            196         49       projections only: 352.3M

[Inspect Selection]                        [Use in Experiment →]
```

Plot every real score, including ties. Show a movable boundary after the last selected rank. A bend can prompt exploration, not prove the optimal cutoff. The count table is an architectural example, not a measurement:

| Policy | Unique trainable parameters | Share of 1,720,574,976 |
|---|---:|---:|
| Full | 1,720,574,976 | 100% |
| Top 50% + tied embedding | 1,015,808,000 | 59.0% |
| Top 25% + tied embedding | 663,486,464 | 38.6% |
| Top 25% projections only | 352,321,536 | 20.5% |

## Interactive editor · shared design for PR 04

PR 02 ships inspection and a read-only Spectrum preview. The following editing controls belong to [PR 04](c-selection-controls.plan.md), after PR 03 supplies the resolver. Selecting a cell in inspection mode must never edit it.

One row is one transformer block (decoder layer), not one attention head. Show **every** discovered block in network order, including 00–27 for Qwen3-1.7B. The overview above is abbreviated only for print. Each block contains attention and MLP projections alongside residual paths and normalization. Only eligible matrices are editable. Keep embeddings/head outside the grid; list excluded weights and reasons in the inventory. A row selection is not full fine-tuning of every parameter in that block.

```text
Selection   [Spectrum] [Random] [Block range] [Custom] [Full]
View        [Importance] [Selection] [Importance + Selection ✓]

                Attention            MLP           Selection summary
Block        Q    K    V    O    Gate  Up  Down    Custom · from Spectrum-25
03          [●]  [●]   ·   [●]    ·    ·   [−]     +2 added / −1 excluded
04           ·    ·   [●]   ·     ·   [●]   ·      50 / 196 projections
…                                                  659,292,160 trainable
24          [+]  [●]   ·    ·     ·    ·   [●]     38.3% · 1,061,282,816 frozen
25          [+]   ·    ·    ·    [●]   ·    ·      BF16 trainable weights 1.23 GiB

[●] Automatic   [+] Added   [−] Excluded   · Frozen   — Unavailable
[Undo] [Redo] [Reset to Spectrum]    [Save selection] [Create matched control]
                                             [Use in experiment →]
```

Illustrative edit to a 25% mask with tied embeddings: add Q in blocks 24 and 25 and exclude Down in 03. The net change is +1 matrix but **−4,194,304 parameters**. Keep original score shading independent of selection outlines and origin markers. Only the backend-confirmed mask can be saved. Keep the summary sticky (collapsible on narrow screens), including unique trainable/frozen counts, affected blocks, attention/MLP/embedding totals and weight-only memory by dtype. Exclude gradients, optimizer state and activations from that estimate.

| Action | Result |
|---|---|
| Hover or focus / inspect button | Preview without editing / open a keyboard-accessible drawer, then restore focus on close. |
| Click, tap or Space on a matrix | Toggle that eligible weight. Editing a generated preset creates a Custom draft; never mutate the source. |
| Row / family / Attention or MLP checkbox | Toggle all eligible cells in scope. Mixed state selects all; unavailable cells stay locked. Show affected count. |
| Shift-click or explicit From/To | Apply the anchor state across an inclusive block range in the same column. Offer equivalent keyboard controls. |
| Undo / redo / reset | Treat each bulk action as one edit. Reset removes overrides and restores the exact parent. Confirm before changing a preset or cutoff with outstanding edits. |

```text
Module inspection                                      ×
Block 03 · Query projection   model.layers.3.self_attn.q_proj.weight
2,048 × 2,048   4,194,304 parameters   BF16 8 MiB
SNR 0.0842      Family rank 3/28      Selected by Spectrum
Current: trainable · automatic                         [Freeze module]
ⓘ Produces queries used to determine which tokens receive attention.

Trainable parameters by network depth     [Counts | % of eligible projections]
Block 00   AA......................     8.3%
Block 01   AXXXXXX.................    29.2%
Block 02   AXXXXXX.................    29.2%
Block 03   AAAAA...................    20.8%
…          A attention · X MLP · . frozen
Overlay    [Saved Spectrum] [Matched random] [Last seven blocks]
```

Render a stacked bar per block, using actual unique parameter counts, not selected cell counts. Keep non-block weights separate. Link focus between bar, heatmap and accessible table. Compare masks only for the same inventory, with overlap counts and early/middle/late distributions. Without a scan, allow inventory-based editing but disable SNR views with an explanation.

## Deferred: singular-value detail

```text
Block 03 · self_attn.q_proj        Frequency
       ███
      █████
    █████████          │
  █████████████        │   ▪  ▪    ▪
───────────────────────ε────────────────
          Noise        │     Signal
Threshold 1.84    Signal 124    Noise 1,924    SNR 0.0842
```

Concept only. Requires retained histograms or explicit recomputation; never synthesize a distribution from a scalar score. Defer automatic elbow detection and exact parameter-budget optimization. Individual neuron and scalar-weight editing are out of scope.

## PR 02 · Analysis dashboard and read-only preview

- [ ] Build the full scrollable grid with sticky headers, compact overview, zoom, inspection drawer and depth bars. Test 28 and 80+ blocks, missing families and tied aliases. Keep individual cells read-only until PR 04.

- [ ] Add a model-analysis feature with separate scan controls, chart adapters, accessible table and selection drawer. Use typed InfoHint, strict Zod validation and query keys including root, revision and analysis ID.
- [ ] Expose backend preview by analysis ID, family cutoff and embedding policy. Return names, counts, affected blocks and fingerprint. Debounce edits, ignore stale replies and disable draft handoff on mismatch.
- [ ] Show explicit scan review, progress, partial, unsupported, stale and empty states. Opening a page never launches compute. Keep handoff disabled until plan D supports dispatch.
- [ ] Offline tests: replay tied weights and equal scores, missing cells vs zero, malformed responses, threshold updates and late replies. Verify chart cleanup on navigation.
- [ ] Manual: change 25% to 50%, toggle embeddings, inspect a cell by keyboard and confirm matching table and preview without rescanning. Check mobile, both themes, reduced motion and focus restoration.

**Evidence:** [Offline review and limitations](quick-review.md). Checklists remain acceptance criteria, not claims of live verification. After acceptance: `docs/handbook/b-analysis-workspace.md`.
