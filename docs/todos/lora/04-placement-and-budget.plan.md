# 1.2.13 · PR 04 — Adapter placement and model-wide budget

**Implemented · [#65](https://github.com/Ocean-code-1995/gradient-gym/pull/65) · manual acceptance pending** · [Roadmap](../README.md#checkpoint-1213--lora-and-interactive-adapter-configuration) · [Architecture](../../architecture.md#lora-adaptation) · Requires [PR 03](03-matrix-explorer.plan.md) · Next [PR 05](05-checkpoints-and-jobs.plan.md)

## Problem and outcome

Before: the explorer explains a single matrix. After: choose exactly which modules receive adapters, inspect any cell without changing selection and see the complete budget before compute review. This is a placement map, not a Spectrum heatmap. No ranking, automatic optimization or per-block ranks.

## Placement wireframe

```text
Adapter placement ⓘ                       [Lightweight ▾] [Reset]
[Query + Value ✓] [All attention] [All linear] [Custom]
Attention    ☑ Q   ☐ K   ☑ V   ☐ O      MLP   ☐ Gate   ☐ Up   ☐ Down
Blocks       [All blocks ▾] [From 00] [To 27] [Apply range]
             28 / 28 blocks · 56 / 196 eligible projections

                 Attention                 Feed-forward
Block          Q    K    V    O           Gate   Up   Down
 00            ■    □    ■    □            □     □     □
 01            ■    □    ■    □            □     □     □
 02            ■    □    ■    □            □     □     □
 …             …    …    …    …            …     …     …
 12           [■]   □    ■    □            □     □     □
 …             …    …    …    …            …     …     …
 27            ■    □    ■    □            □     □     □
■ Adapter enabled   □ Frozen only   — Unsupported   [ ] Inspecting
Block 12 / q_proj · 2048 × 1024 · r16 · 49,152 added   [Inspect]
```

Example shows Lightweight edited to rank 16, alpha 32; mark modified values Custom. Render every available block (ellipsis only in this sketch). Sticky row/column headings, horizontal scroll or block-by-block list on phones. Toggle cells by click/Space; focus or Inspect updates PR 03 without changing targets. Header toggles apply to eligible rows/columns with mixed states. Ranges are inclusive, zero-based, applied explicitly to selected families. Confirm destructive replacement of manual placement.

| Editable preset | Rank | Alpha | Dropout | Placement |
| --- | ---: | ---: | ---: | --- |
| Lightweight | 8 | 16 | 0.05 | Q + V |
| Balanced | 16 | 32 | 0.05 | Q, K, V, O |
| High capacity | 64 | 128 | 0.05 | All eligible linear projections |

Bias none throughout. Start with Balanced, not a claim of optimality. Placement buttons change targets only; named presets change all listed fields. Exclude heads, embeddings and unsupported layers. Discover dimensions per projection; do not assume seven columns on every model.

### Budget wireframe · Qwen3-0.6B, Q + V, rank 16

```text
Parameter budget ⓘ                            Model-wide
Base parameters (unique)                         ~596 M
Trainable adapters                            2,293,760
Adapter / base                                   ~0.385%
Target modules                                 56 / 196
BF16 adapter tensors only                       4.59 MB
Full   ████████████████████████████████          100%
LoRA   ▏                                         0.385%
[Inspect exact targets]          [Apply to draft]
```

Q adds 49,152 per block, V adds 32,768. Across 28 blocks: 28 × 81,920 = 2,293,760. At two bytes each: 4,587,520 bytes. Use actual unique counts at runtime. Distinguish adapter/base from trainable/(base + adapter). Show bytes as an assumption, not optimizer, activation, total VRAM or measured file size. Never promise speedup.

```mermaid
flowchart LR
  P[Preset or cell edits] --> T[Exact target set]
  T --> B[Budget preview]
  B --> V[Backend validation]
  V --> D[Single training draft]
  D --> R[Review invalidated on edit]
```

## Proposed folder structure

```text
dashboard/src/features/training/strategies/lora/
  PlacementMap.tsx, TargetPresets.tsx, ParameterBudget.tsx
  placement.ts, useAdapterPreview.ts, PlacementMap.test.tsx
dashboard/src/features/training/steps/ModelStep.tsx
src/gradient_gym/selection/lora.py      shared resolver from PR 01
src/gradient_gym/pipeline/drafts.py     persistence and identity
```

## Implementation checklist

- [ ] Reuse inventory metadata, not saved Spectrum masks. Bind map and explorer to one draft. Preserve existing saved selections when switching strategies. Changing base or revision requires a fresh preview; never silently transfer targets.
- [ ] Add loading, missing metadata, no eligible modules, empty selection, stale response and rank-too-large states. Disable apply until valid. Persist exact custom targets; regenerate automatic names without overwriting manual ones.
- [ ] Test every preset, irregular blocks, mixed states, keyboard labels, range boundaries, stale requests, YAML/draft round trips and parameter parity. Review remains gated until PR 05.
- [ ] Manual: reproduce the Q+V example. Disable block 12 Q: 55 targets and 2,244,608 added. Inspect without toggling, save, restore and verify identical targets and numbers.

## Verification and handoff

- [x] Run `make check` and `make web` with offline fixtures. Record results and limitations here. No paid jobs, Hub writes or downloads for acceptance.
- [ ] Complete the manual scenario above and request explicit user acceptance. Only then add “Adapter placement and model-wide budget” to the LoRA guide in the [handbook](../../handbook/README.md).

Offline evidence: target selection and budget fixtures. Human acceptance pending. No live GPU run or Hub publication verified. Remaining checklist items are review criteria, not claims of manual verification.
