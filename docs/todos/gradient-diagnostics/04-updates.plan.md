# Checkpoint 1.2.18 · PR 04 — Parameter updates and Spectrum analysis

**Awaiting acceptance** · Implementation approved; offline verification only. · [Roadmap](../README.md#checkpoint-1218--gradient-and-optimization-diagnostics) · [Shared contracts](../../architecture.md#gradient-and-optimization-diagnostics)

## Problem and outcome

Before: gradient magnitude says little about the change AdamW actually applied. Frozen modules have no observed parameter gradients in Spectrum. After: inspect measured changes independently of gradients, and overlay a verified Spectrum mask on **matched Full SFT** observations. Deliver after [PR 03](03-distributions.plan.md); the correlation uses recorded full-matrix RMS summaries, not histogram samples.

## Wireframes (synthetic)

```text
Training   [Loss | Gradients | Parameter updates]
Block 12 / q_proj    [Update RMS | Relative change]   [Step 20 ▾]
                    measured update trend
▸ Before/after sample size · optimizer · learning rate · precision

Gradients / Spectrum analysis                         Exploratory
Source: Full SFT · mask: Spectrum 25 · score: pretrained SNR
[Family: q_proj ▾] [Median across measured updates ▾]
RMS  │    ○          ●  ●
     │  ○   ○    ●
     └─────────────────── SNR
● selected   ○ eligible but excluded   matched N / eligible N
Spearman ρ: —   Exclusions ▸              [Accessible table]
```

## Optimizer lifecycle

PR 02 introduces the step-end protocol. PR 04 extends that same callback with sampled snapshots, not another observer. See [monitor ownership](../../architecture.md#monitor-lifecycle-and-persistence).

```text
src/gradient_gym/
  training/diagnostics/
    callbacks.py     GradientMonitorCallback forwards optimizer events
    monitor.py       transient independent before samples and pending rows
    updates.py       pure compute_parameter_update on matched coordinates
    records.py       add frozen ParameterUpdate
  artifacts/optimization.py   persist only scalar update records
  pipeline/optimization.py    join verified Full SFT observations to Spectrum
dashboard/src/features/optimization/{ParameterUpdates,SpectrumActivity}.tsx
```

Proposed Python excerpts. Callback methods below show the clipping-enabled path. On verified no-clip paths, capture the pending gradients first as specified in [PR 02](02-modules.plan.md). Snapshot methods are no-ops unless Research or Custom requests updates and the step is pending.

```python
@dataclass(frozen=True, slots=True)
class ParameterUpdate:
    name: str
    step: int
    sample_size: int
    update_rms: float | None
    relative_change: float | None

# GradientMonitorCallback(TrainerCallback) method excerpts
def on_pre_optimizer_step(
    self, args: TrainingArguments, state: TrainerState,
    control: TrainerControl, **kwargs: Any,
) -> None:
    self.monitor.capture_before_update(kwargs["model"], state.global_step + 1)

def on_optimizer_step(
    self, args: TrainingArguments, state: TrainerState,
    control: TrainerControl, **kwargs: Any,
) -> None:
    if self.step_applied():
        self.monitor.capture_after_update(kwargs["model"], state.global_step + 1)
    else:
        self.monitor.discard_pending()

def on_step_end(
    self, args: TrainingArguments, state: TrainerState,
    control: TrainerControl, **kwargs: Any,
) -> None:
    batch = self.monitor.finish_pending(state.global_step)
    if batch is not None:
        self.publish(batch)
```

The adapter must verify the optimizer result at the post-step boundary. An incremented trainer counter alone is insufficient. Bind `step_applied` to the verified backend signal; unknown means discard. Record gaps separately. `finish_pending` returns a projected artifact batch only for the matching, confirmed update, consumes it once and clears state. Use `writer.log_optimization` as the sink. Do not let a failed write carry snapshots into the next step.

```python
# SupervisedFineTuning.train, monitored branch only
try:
    output = trainer.train()
finally:
    monitor.close()  # discard unfinished work; release samples even on cancel
```

Gather detached **copies** at PR 03's stable coordinates before the optimizer mutates weights. After the update gather those same coordinates, promote before subtraction, reduce immediately and release both samples. Never keep a view into live weight storage. The existing end-of-training frozen-weight check remains independent.

## Update choices and final Review

```text
Research                                      Custom
☐ Include sampled parameter updates ⓘ         ☐ Absolute parameter updates ⓘ
                                              ☑ Relative parameter updates ⓘ

Review → Gradient diagnostics                                 [Edit]
Custom · 1 measurement · Relative parameter updates
Scope: trainable q_proj · every 10 updates · 15 planned / 140
Up to 4,096 coordinates per tensor · estimated storage: …
▸ Show selected measurements and enabled charts
```

Research enables both updates together on explicit opt-in. Custom can request either alone. For updates-only Custom, start a pending step at the verified pre-optimizer callback, with no gradient scan or pre-clip trainer override. Share snapshots when both are selected. Compute the denominator only for relative change. Serialize only requested outputs; distinguish an undefined relative result (zero denominator) from a disabled measurement using the policy.

| Right-aligned hint | Hover or focus | Click or tap |
| --- | --- | --- |
| Include sampled parameter updates | Check how much the optimizer actually changes weights. | Adds two temporary samples per chosen tensor; no raw weights are saved. |
| Absolute parameter updates | Measure typical weight movement in the tensor's own units. | Sampled RMS shows magnitude, not direction or model quality. |
| Relative parameter updates | Compare movement with the starting weight magnitude. | A zero starting norm makes the ratio undefined, not zero. |

Before approval, Review shows the immutable resolved policy and edit destination, not just the preset name. For Off, omit estimates, scope and cadence. For scalar-only configurations omit sampling controls. Capture settings cannot be modified from a running visualization.

## Implementation checklist

- [ ] Extend `GradientMonitor` and `GradientMonitorCallback` for opt-in Research or Custom snapshots and implement `training/diagnostics/updates.py`. Verify no allocations when neither update is enabled, no full matrix clones, and no reuse of initial-to-final probes.
- [ ] Trace one accumulated update through pre-clip, before, after, step end and writer. Assert identical step IDs, exactly one publication, no stale snapshots after in-place updates, skip, unknown result, exception, cancellation, duplicate callbacks or retry. Confirm bounded memory and unchanged optimizer results.
- [ ] Reduce actual changes to sampled RMS(ΔW) and ||ΔW||₂ / ||W_before||₂ on identical positions. A zero denominator yields unavailable. Example: [3, 4] → [3, 5] gives 1/5 = 20% relative change. Do not substitute learning rate × gradient for adaptive updates. Label stored precision and LoRA factor changes; do not imply they equal the effective BA change.
- [ ] Extend `artifacts/optimization.py` and `features/optimization/ParameterUpdates.tsx`. Plot measured steps only. No raw weights, optimizer moments or sampled values leave the worker. Separate initial/final verification, per-step samples and cumulative effects.
- [ ] In `pipeline/optimization.py` join verified pretrained Spectrum scores and mask to Full SFT diagnostics by pinned base revision, inventory, canonical name, shape and analysis fingerprint. Check dataset, split, objective, batch, schedule and seed before labeling a matched run comparison. No automatic rescans, downloads or backward passes.
- [ ] Restrict to eligible scored matrices, excluding forced inclusions, aliases, unscored tensors and missing observations with counts. Use a common recorded step set. Default to one module family and median pre-clip RMS per matrix. Report coverage and timing; flag that later gradients reflect the evolving Full model.
- [ ] Compute descriptive Spearman correlation with average ranks for ties. Show unavailable for constant axes or fewer than three valid matrices. No p-values treating modules or steps as independent replications. Do not claim causality, selection optimality or benchmark improvement.
- [ ] Add `features/optimization/SpectrumActivity.tsx` with labeled axes, distinct symbols, layer hover and accessible rows. Link points back to the gradient inspector. Keep this conditional on verified evidence; do not add a global Spectrum comparison tab.
- [ ] Test known rank order, ties, zero denominator, skipped updates, incompatible revisions, partial coverage, mismatched masks and role reversal. Check that a Spectrum-only run never supplies fabricated gradients for excluded tensors.

- [ ] Add “Include sampled parameter updates” under Research, off by default. Expose independent Custom checkboxes and right-aligned hints. Carry the choices through draft, estimate, review and receipt. Distinguish disabled from missing measurements in the inspector.
- [ ] Repeat the [performance and parity protocol](01-global.plan.md#performance-and-parity-protocol-for-all-four-prs) with updates enabled and disabled. Apply the <5% target to the entire Research mode, not an additional allowance. Include snapshot memory, device transfers, queue drops and final flush. Check Compare shows both recording policies and does not attribute runtime differences solely to strategy when policies differ.

- [ ] Exercise Off, Standard, Detailed, Research with and without updates, and Custom absolute-only, relative-only and both. Assert no snapshots when disabled, no gradient scans for updates alone and no unrequested fields in worker payloads. Verify Review, run detail and Compare distinguish unavailable, disabled and measured zero.

## Acceptance

Run `make check` and `make web`. On matched synthetic data, increasing scores and increasing RMS across three matrices give ρ = 1. Swap the model order; the source remains Full SFT. Remove the Full history and expect an explanation, not zero activity. Historical runs without detailed telemetry retain PR 01 only.

**Decision:** keep this research view only if users can identify a concrete follow-up hypothesis. No new training, automatic selection changes or tuning on held-out benchmark outcomes.

## Verification record

Offline checks at the end of the series: `make check` (350 tests, lint, types and lock) and `make web` (86 tests, types and build) passed. Verified sampled changes, skipped steps, zero denominators, tied ranks, mask mismatch, swapped roles and Research opt-in with synthetic fixtures. GPU memory and overhead have not been measured. No paid runs. Unchecked items remain acceptance or follow-up work. Human acceptance pending. After explicit acceptance, incorporate this section into the [handbook](../../handbook/README.md) guide on interpreting optimization diagnostics.
