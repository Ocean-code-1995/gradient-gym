# 1.2.13 · PR 01 — Configuration, validation and parameter calculations

**Implemented · [#62](https://github.com/Ocean-code-1995/gradient-gym/pull/62) · manual acceptance pending** · [Roadmap](../README.md#checkpoint-1213--lora-and-interactive-adapter-configuration) · [Architecture](../../architecture.md#lora-adaptation) · Next [PR 02](02-peft-training.plan.md)

## Problem and outcome

Before: training.selection accepts full weights or a saved mask. Neither describes new tensors. After: one LoRA recipe resolves exact projection paths, matrix shapes and budget before allocating a GPU. Preview only in this PR; fail closed at every execution entry point until PR 05. Never fall through to full training.

### Proposed YAML fragment

```yaml
training:
  method: sft
  selection:
    strategy: lora
    rank: 16
    alpha: 32
    dropout: 0.05
    bias: none
    targets:
      families: [q_proj, v_proj]
      blocks: all
```

Accept either family + all/explicit zero-based blocks or exact module paths (e.g. model.layers.12.self_attn.q_proj), not both. The backend expands editable intent against a pinned module inventory, not substring matches. Resolve tensor names to linear module paths explicitly. Reject duplicates, unsupported aliases, tied projections, missing targets, empty sets, stale revisions and mismatched shapes. No Spectrum score or SVD required.

```mermaid
flowchart LR
  YAML[CLI or draft] --> V[Typed selection]
  V --> R[Resolve exact targets]
  I[Pinned inventory] --> R
  R --> P[Shapes and counts]
  P --> A[Reviewed fingerprint]
```

### Review wireframe · illustrative

```text
Qwen3-0.6B · block 12 · q_proj             Preview only
Frozen W₀  2048 × 1024                       2,097,152
A            16 × 1024                          16,384
B          2048 × 16                            32,768
Adapter / original projection              49,152 · 2.34%
α 32 / r 16 = 2×                           Bias: none
Invalid rank 2049 · choose 1–1024 for this projection.
```

For an output-by-input weight (m,n), count r(m+n) added scalars; sum across distinct targets. The percentage above uses mn, not the whole model. Require integer r ≥ 1 and ≤ the smallest targeted dimension, positive finite alpha, dropout in [0,1), bias none, SFT and a supported pinned base. Validate standard scaling only. No quantization, per-layer ranks, adapter stacking or parent continuation.

| Rank | Added parameters | Relative to this projection |
| ---: | ---: | ---: |
| 4 | 12,288 | 0.59% |
| 8 | 24,576 | 1.17% |
| 16 | 49,152 | 2.34% |
| 32 | 98,304 | 4.69% |
| 64 | 196,608 | 9.38% |
| 128 | 393,216 | 18.75% |

## Proposed folder structure

```text
src/gradient_gym/
  config/models/recipe.py       extend selection union
  config/models/lora.py         input and resolved contracts
  selection/lora.py             matching and exact budget math
  pipeline/lora_preview.py      combine inventory and policy
  api/ + cli/                   thin preview adapters
  execution/capabilities.py     dispatch gate
configs/experiments/            example recipe
tests/unit/selection/           formula and identity fixtures
```

## Implementation checklist

- [ ] Add versioned preview with model and commit, inventory identity, sorted targets, shapes, base count, adapter count, precision assumption and digest over all effective settings. Preserve legacy full and saved recipes unchanged.
- [ ] Resolve available local metadata without loading weights; explicitly request missing inventory rather than downloading silently. Return field-specific errors through Python, terminal and API.
- [ ] Supply shared presets for PR 04. Reject invalid intent before review; recompute approved contents on changes. Keep UI-only scaling locks outside the execution digest.
- [ ] Test rectangular and square projections, mixed dimensions, aliases, nonfinite inputs, reordered targets, stale fingerprints, round-trip YAML, CLI/API equivalence and blocked execution.
- [ ] Manual: preview the fixture above, double rank to 32 and verify 98,304; replace the target with an unknown path and verify a corrective error without allocation.

## Verification and handoff

- [x] Run `make check` and `make web` with offline fixtures. Record results and limitations here. No paid jobs, Hub writes or downloads for acceptance.
- [ ] Complete the manual scenario above and request explicit user acceptance. Only then add “Configuration, validation and parameter calculations” to the LoRA guide in the [handbook](../../handbook/README.md).

Offline evidence: configuration and projection budget fixtures. Human acceptance pending. No live GPU run or Hub publication verified. Remaining checklist items are review criteria, not claims of manual verification.
