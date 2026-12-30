# 1.2.13 · PR 03 — Interactive matrix explorer and scaling

**Implemented · [#64](https://github.com/Ocean-code-1995/gradient-gym/pull/64) · manual acceptance pending** · [Roadmap](../README.md#checkpoint-1213--lora-and-interactive-adapter-configuration) · [Architecture](../../architecture.md#lora-adaptation) · Requires [PR 02](02-peft-training.plan.md) · Next [PR 04](04-placement-and-budget.plan.md)

## Problem and outcome

Before: the strategy selector says “LoRA adapters · planned”. After: select LoRA under SFT, inspect a real projection and configure its shared rank visually. Start with the backend preset inventory; PR 04 adds arbitrary placement. Allow draft editing only, with clear execution gating. No chart dependency or invented weights.

## Desktop wireframe · schematic, not to scale

```text
Training / Model & strategy                           [Save draft]
Objective  [SFT ✓]   DPO · planned   GRPO · planned
Strategy   [Full fine-tuning] [Spectrum] [LoRA ✓] [Manual] [Random]

LoRA matrix explorer ⓘ                 Qwen/Qwen3-0.6B · pinned
Inspect block [12 ▾]   Projection [self_attn.q_proj ▾]   Targeted

                                                    n = 1024
                                               ⎡■■■■■■■■■■■■■■⎤
                                               ⎣■■■■■■■■■■■■■■⎦ r = 16
                                                      ↕  A
                                            ×
              n = 1024                r = 16         n = 1024
          ⎡░░░░░░░░░░░░░░⎤            ⎡■■⎤     ┌┄┄┄┄┄┄┄┄┄┄┄┄┄┄┐
          ⎢░░░░░░░░░░░░░░⎥            ⎢■■⎥     ┊              ┊
 m = 2048 ⎢░░░░░░░░░░░░░░⎥  +   α/r · ⎢■■⎥ ↔   ┊      ΔW      ┊ m = 2048
          ⎢░░░░░░░░░░░░░░⎥            ⎢■■⎥     ┊              ┊
          ⎣░░░░░░░░░░░░░░⎦            ⎣■■⎦     └┄┄┄┄┄┄┄┄┄┄┄┄┄┄┘
           Frozen W₀                 Trainable B    Implicit update
          2048 × 1024                2048 × 16       2048 × 1024
          2,097,152                   32,768        A: 16 × 1024 · 16,384

 W = W₀ + ΔW      ΔW = (α/r) · BA       (m × r) · (r × n) → (m × n)
 49,152 trainable in this module · 2.34% of W₀    Typically r ≪ min(m,n)

 Rank r    1 ── 4 ── 8 ──●16 ── 32 ── 64 ── 128       [16 ↕]
 Alpha α   ──────────────●──────────────────────       [32 ↕]
 Scaling   [0.5×] [1×] [2× ✓] [4×]        α / r = 32 / 16 = 2×
 ☑ Maintain scaling when changing rank              Dropout [0.05]
 ▸ Explain matrix multiplication
```

The dashed footprint is the scaled update, not another factor or a stored trainable matrix. Draw A directly above it and B directly left, with identical outer spans. Use native SVG brackets, shared inner span and exact accessible labels. Slate W₀, mint A/B and r, violet dashed ΔW, neutral m/n. Preserve legibility at low ranks via bounded schematic thickness; never claim proportional cell counts. Label m = output rows and n = input columns, even for square modules.

### Interaction and teaching mode

```text
 Rank 8               Rank 16               Rank 32
      [■■■■■■]             [■■■■■■]               [■■■■■■]
                           [■■■■■■]               [■■■■■■]
                                                  [■■■■■■]
 [■]  ┊  ΔW  ┊       [■■]  ┊  ΔW  ┊       [■■■■]  ┊  ΔW  ┊
 24,576 params       49,152 params        98,304 params

 ▾ Explain matrix multiplication · illustrative indices, not weights
 B row i             A column j              BA element i,j
 [░░░░]               [░░█░░░]               [░░░░░░]
 [████]       ×       [░░█░░░]       →       [░░●░░░]
 [░░░░]               [░░█░░░]               [░░░░░░]
                      [░░█░░░]
 (BA)ᵢⱼ = Σₖ₌₁ʳ Bᵢₖ Aₖⱼ      ΔWᵢⱼ = (α/r) · (BA)ᵢⱼ
```

Hover/focus/tap a result cell to link B's row and A's column. Provide keyboard index selection. Highlight r on both factors; m links W₀/B/ΔW and n links W₀/A/ΔW. Matrix focus reveals shape, status and count (ΔW: implicit, zero additional stored parameters). Inspection never toggles targets.

```text
Narrow layout · block 12 / q_proj
Frozen W₀ [2048 × 1024]
                  A [16 × 1024] ↕
B [2048 × 16] ↔   ┊ΔW 2048 × 1024┊
Rank [16] ─────●────  Scale 2×
[Explain]             [Placement]
```

## Proposed folder structure

```text
dashboard/src/features/training/strategies/
  StrategySelector.tsx
  lora/
    MatrixExplorer.tsx, MatrixDiagram.tsx
    RankControls.tsx, MultiplicationGuide.tsx
    geometry.ts, scaling.ts, explorer.css
    MatrixExplorer.test.tsx
dashboard/src/api/                 validated preview and recipe transport
```

## Implementation checklist

- [ ] Add a typed strategy branch; never parse LoRA as full. Bind slider, numeric field, presets, B right-edge drag and A bottom-edge drag to one rank. Pointer capture, cancellation, keyboard arrows and manual numbers must agree. Keep m/n read-only.
- [ ] Maintain α/r by default (8/16, 16/32, 32/64, 64/128 as rank/alpha). Unlocked changes keep alpha fixed. Reject invalid values visibly, never silently round a linked alpha. Preserve explicit alpha and dropout through YAML and drafts.
- [ ] Preview locally from validated shape metadata during drag; commit once on release, invalidate review, reconcile server totals, discard late responses. Restore prior value on Escape. Avoid remote calls per pixel.
- [ ] Implement educational disclosure, typed InfoHint, focus restoration, accessible SVG descriptions and numeric alternatives. Test Dark/Light/System, reduced motion, touch, resizing, extreme shapes and rank bounds.
- [ ] Manual: drag B from 16 to 32; A grows, alpha becomes 64, ΔW stays 2048 × 1024. Drag A back, inspect row/column highlights, unlock scaling, change rank and verify alpha stays fixed.

## Verification and handoff

- [x] Run `make check` and `make web` with offline fixtures. Record results and limitations here. No paid jobs, Hub writes or downloads for acceptance.
- [ ] Complete the manual scenario above and request explicit user acceptance. Only then add “Interactive matrix explorer and scaling” to the LoRA guide in the [handbook](../../handbook/README.md).

Offline evidence: dashboard matrix and rank controls. Human acceptance pending. No live GPU run or Hub publication verified. Remaining checklist items are review criteria, not claims of manual verification.
