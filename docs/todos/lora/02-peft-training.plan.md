# 1.2.13 · PR 02 — PEFT training and parameter verification

**Implemented · [#63](https://github.com/Ocean-code-1995/gradient-gym/pull/63) · manual acceptance pending** · [Roadmap](../README.md#checkpoint-1213--lora-and-interactive-adapter-configuration) · [Architecture](../../architecture.md#lora-adaptation) · Requires [PR 01](01-configuration-and-budget.plan.md) · Next [PR 03](03-matrix-explorer.plan.md)

## Problem and outcome

Before: SupervisedFineTuning applies freeze(model, selection) to original tensors. After: the same trainer can exercise a reviewed LoRA configuration on a tiny offline model. Full and saved strategies keep the existing verification path. Public submission remains gated until durable save and reload exist in PR 05.

```mermaid
flowchart LR
  M[Load pinned base] --> C{Strategy}
  C -->|Full or saved| F[Existing freeze path]
  C -->|LoRA| L[Inject PEFT once]
  L --> V[Check targets and frozen base]
  V --> T[Shared SFT trainer]
  F --> T
  T --> G[Gradient and optimizer checks]
  G --> U[Updates and evidence]
```

Use [PEFT LoRA](https://huggingface.co/docs/peft/en/package_reference/lora) in the optional training dependency set. Pin a compatible version in the lock; no custom layer implementation. Wrap once before trainer construction, never also pass a second injection config. Match exact reviewed paths even when two blocks share a suffix. Seed before initialization. Keep native loss, assistant masking, tokenization, device requirements and effective schedule unchanged.

### Execution details wireframe · synthetic

```text
SFT · LoRA · r16 · α32 · 2×                  CUDA required
✓ Pinned base and target shapes match
✓ 56 projections · 112 adapter tensors · 2,293,760 trainable
✓ Optimizer contains adapters only
◉ Verifying weight updates                   Base frozen
[Inspect parameter evidence]
```

An initially zero B can make the first gradient of A zero. Do not require every tensor to change on the first step. Require finite loss and gradients, an effective adapter update after optimization and no base parameters in optimizer groups. Distinguish full fixture equality from sampled runtime checks.

## Proposed folder structure

```text
pyproject.toml + uv.lock                optional training dependency
src/gradient_gym/
  training/sft.py                       single trainer owner
  training/lora.py                      lazy PEFT injection
  selection/verification.py             common optimizer invariants
  selection/lora_verification.py        adapter identity and evidence
  artifacts/events/                     existing phase mechanism
tests/unit/training/test_lora.py        deterministic tiny transformer
tests/integration/test_worker_archive.py
```

## Implementation checklist

- [ ] Verify locked Transformers, TRL and PEFT compatibility, lazy imports, core-only installation and packaged worker imports. Report a missing extra before dispatch.
- [ ] Re-resolve modules against the loaded base; assert actual paths, A/B shapes, counts and trainable flags. Reject unmatched paths, extra trainable heads or bias and duplicate wrapping.
- [ ] Extend parameter evidence with adapter identity, resolved paths, names, dtypes, rank, alpha, dropout, base count and update checks. Emit safe setup/failure milestones through existing monitoring. Never record tensor contents.
- [ ] Exercise real PEFT on a tiny locally constructed model, including non-reentrant gradient checkpointing. Check initial eval logits against base, frozen base equality after updates, changed adapter output, optimizer exclusions, invalid gradients and deterministic initialization.
- [ ] Run full/saved-mask regressions, including replay and missing GPU failure. No silent CPU fallback; CPU is explicit only in fixtures.
- [ ] Manual: inspect a two-update fixture, verify only adapter parameters changed, then tamper with one reviewed dimension and observe rejection before trainer initialization.

## Verification and handoff

- [x] Run `make check` and `make web` with offline fixtures. Record results and limitations here. No paid jobs, Hub writes or downloads for acceptance.
- [ ] Complete the manual scenario above and request explicit user acceptance. Only then add “PEFT training and parameter verification” to the LoRA guide in the [handbook](../../handbook/README.md).

Offline evidence: tiny Qwen adapter gradient and update checks. Human acceptance pending. No live GPU run or Hub publication verified. Remaining checklist items are review criteria, not claims of manual verification.
