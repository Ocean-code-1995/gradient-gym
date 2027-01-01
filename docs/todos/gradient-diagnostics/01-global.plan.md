# Checkpoint 1.2.18 · PR 01 — Global gradient norm, learning rate and clipping

**Awaiting acceptance** · Implementation approved; offline verification only. · [Roadmap](../README.md#checkpoint-1218--gradient-and-optimization-diagnostics) · [Shared contracts](../../architecture.md#gradient-and-optimization-diagnostics)

## Problem and outcome

Before: two loss curves change at step 2. The event history has gradient norms, but Compare drops them. After: hover at step 2 to see the measured norms and learning rates alongside loss. No new inference, training or checkpoint download.

### Recorded acceptance case

Qwen3-0.6B Development, grouped MBPP, seed 42, requested learning rate 1e−5. Each history has 140 distinct measured updates. Summaries below use the stored global norms, not smoothed values.

| Run | Min | Median | Peak | Peak step | Final |
| --- | ---: | ---: | ---: | ---: | ---: |
| Full SFT · dc8b41b1 | 3.000 | 3.969 | 21.750 | 2 | 9.000 |
| Spectrum 25 · b2d996bf | 2.406 | 3.258 | 14.750 | 2 | 7.250 |

All readings exceed 1.0, the inspected local trainer default. Neither archive establishes the effective threshold. Show **clipping unknown**, not 100% clipped. Norms combine different numbers of trainable coordinates; smaller does not mean better. No diagnosis of convergence from a peak alone.

## Wireframe

```text
Compare / Training                 [Loss] [Gradients]
● R Full SFT                          ◆ C Spectrum 25
Global L2 norm ⓘ             [Linear | Log] [Reset zoom]
  22 │ ●             ┆
  14 │ ◆             ┆       hover: step, both norms, LR
   0 └───────────────┴─────────────────────── update
Learning rate        ┆                 [Show loss ✓]
     └───────────────┴─────────────────────── update
       Median   Peak @ step   Final   Clipped / observed
R       3.969   21.750 @ 2    9.000   Unknown
C       3.258   14.750 @ 2    7.250   Unknown
▸ Measured values and recording details
```

Schematic only. Use synchronized small multiples, not dual axes. Add the same control to live and saved Run detail with one series. Keep the existing seven Compare tabs. No dependency on paired evaluation.

## Five-mode collection contract

The backend resolves one versioned policy from `training.diagnostics` for dashboard, YAML and CLI. The following is the final UI, released incrementally. Enable Off, Standard and scalar Custom in PR 01, Detailed and module options in PR 02, Research and distributions in PR 03, then updates in PR 04. Never accept an unimplemented option or silently substitute Standard.

| Mode | Recorded measurements | Module cadence |
| --- | --- | --- |
| Off | No optional optimization diagnostics | None |
| Standard (default) | Global gradient norm, clipping observations, learning rate | None |
| Detailed | Standard + RMS, squared-norm contribution, maximum absolute gradient, zero fraction | First, every N updates, final |
| Research | Detailed + histograms and percentiles; optional absolute and relative updates together | Same |
| Custom | Explicit subset of the eleven measurements, no implicit preset | Only when module measurements selected |

**Off means no optional observation, not a different optimizer.** Preserve ordinary losses, progress, safety checks, configured learning rate, optimizer settings and essential run provenance. Keep unrelated hardware monitoring independent. Never disable actual clipping, scheduling or mandatory parameter verification. Filter optional scalar keys before event creation, including alternate names, trainer log forwarding, summaries, remote transport and exports. Do not install diagnostic adapters, allocate snapshots, time diagnostics, create optimization artifacts or start queues. Store the Off decision only. Historical runs with no recorded policy remain unknown; default Standard applies to new recipes only.

### Training and Review wireframes

```text
Model → Data → Training → Compute → Review
Optimization …
Gradient diagnostics                                      ⓘ
[Off] [● Standard] [Detailed] [Research] [Custom]
Standard · Recommended · Monitor stability without module scans
  ✓ Global gradient norm                                 ⓘ
  ✓ Gradient clipping                                    ⓘ
  ✓ Learning rate                                        ⓘ
Every logged optimizer update · no module storage
▸ Available visualizations                               ⓘ

Off selected:
  No optional optimization diagnostics will be recorded.
  Loss, progress and training safeguards remain active.

Review → Gradient diagnostics                       [Edit]
Standard · 3 measurements · no module captures
▸ Show selected measurements
```

Use one responsive radio group below Optimization in [TrainingStep](../../../dashboard/src/features/training/steps/TrainingStep.tsx). Presets show read-only inclusions; Custom has checkboxes. Start from preset copies enabled choices, not a live link. Reset restores that starting selection. Empty Custom offers “Choose Off” and blocks review. Switching to Off clears inactive options from the submitted recipe. Require explicit edits and a fresh review to change the approved policy; never change a running job.

### Info hints

Use [InfoHint](../../../dashboard/src/ui/InfoHint.tsx) with a typed topic aligned to the right of every field, including preset rows. Hover/focus gives the short text below. Click/tap opens an example, enabled charts and a limitation. Escape restores focus. Hint buttons must not toggle settings. Use the same copy in Review.

| Topic | Short explanation | Example or limitation |
| --- | --- | --- |
| Gradient diagnostics | Choose how much of the optimization process to record. | Off hides no training errors; it cannot recover unrecorded measurements later. |
| Global gradient norm | Spot unusually large learning signals. | A spike can prompt inspection; more trainable weights can raise the norm. |
| Gradient clipping | See when training constrains large gradients. | Above a threshold is not proof of clipping. This switch does not change the threshold. |
| Learning rate | Relate changes in step size to loss spikes. | The scheduled rate is not the actual weight change. |
| Available visualizations | See what the selected measurements can show. | A chart still needs valid observations. |

Clipping-only Custom may use a transient norm for a verified comparison but must not persist the norm. Norm-only does not publish clipping frequency. Learning-rate-only produces no gradient series. The backend returns eligible views and missing prerequisites; the UI does not infer availability from a mode label.

## Standard path and class boundaries

Start with the existing [trainer setup](../../../src/gradient_gym/training/sft.py) and [metric projection](../../../src/gradient_gym/artifacts/metrics.py). The [target package layout](../../architecture.md#ownership-and-proposed-files) is incremental. Do not instantiate the monitor or import diagnostic trainer adapters for Standard.

```text
src/gradient_gym/
  config/models/diagnostics.py     DiagnosticsConfig and immutable resolved policy
  training/sft.py                  SupervisedFineTuning + existing Metrics callback
  artifacts/{metrics,writer,reader}.py   reuse existing event and artifact path
  pipeline/{contrasts,comparison_workspace}.py   expose observed scalars
dashboard/src/features/optimization/GradientTrend.tsx
```

Proposed Python excerpt inside trainer setup, not a second logging path:

```python
# Standard branch inside SupervisedFineTuning._initialize_sft_trainer
args = self._configure_sft(context, has_validation=valid)
trainer = SFTTrainer(
    model=model, args=args, processing_class=tokenizer,
    callbacks=[callback(context.path, policy)],
    train_dataset=train_dataset, eval_dataset=eval_dataset,
)
clipping = {"max_grad_norm": trainer.args.max_grad_norm}
```

Here the datasets are the existing prepared partitions. Keep parity checks and persist effective settings alongside runtime metadata, not as observed clipping events. The existing `on_log` captures optional `grad_norm` and `learning_rate`. Preserve omitted fields, validation timing, cancellation and step-zero behavior. ExperimentWriter and ExperimentReader remain the run-level interfaces; a scalar-only run needs no optimization sidecar.

## Performance and parity protocol for all four PRs

These are engineering targets, **not measured slowdowns or pricing estimates**. Use Off as the matched control, retaining ordinary losses, validation, clipping and safety checks. For Custom record the exact selection and measure it separately; no blanket performance guarantee.

| Level | Default collection | Target extra runtime |
| --- | --- | ---: |
| Standard (default) | Existing trainer scalars and effective settings | <1% |
| Detailed (opt-in) | Standard + exact module reductions | <3% |
| Research (opt-in) | Detailed + bounded distributions and optional updates | <5% |

1. Run paired trials on identical hardware with the same model, trainable mask, data order, seeds, optimizer, precision, accumulation, evaluation cadence and dependency versions. Warm up separately, restore initial state, alternate ordering and repeat at least five pairs. Report median and spread of 100 × (enabled time / control time − 1), raw durations, peak memory, storage and missing captures. Use the same wall-clock boundaries from training start through final diagnostic flush, excluding provider queue and unrelated downloads. Synchronize device work at benchmark boundaries, not every step.
2. Compare loss and gradient-norm trajectories, final parameters, optimizer state and training RNG state exactly on deterministic CPU fixtures. For nondeterministic backends establish tolerances from control repeats before testing. No extra backward, optimizer, clipping or unscale calls. A parity failure blocks the path.
3. Benchmark representative Full, Spectrum and LoRA profiles separately at the default cadence; report faster cadences separately. Never meet a target by dropping frames. Mark noisy or unavailable measurements inconclusive. Document misses and optimize or restrict support before acceptance. Keep timing thresholds out of shared CI; use offline functional tests. Hardware trials need separate approval.

### Run detail → Gradients → Diagnostic overhead

```text
Recording: Research · every 10 updates              ⓘ
Captured 15 / 15 planned · 140 updates · 0 dropped
Collection time 1.24 s · Collection share 2.1%
Final diagnostic storage 3.8 MB
End-to-end slowdown: unavailable (no matched benchmark)
```

Synthetic example. Show a compact expandable summary per run, including both roles in Compare. Show measured collection time with timing method and denominator. Collection share is non-overlapping measured collection time divided by the measured training window on the same clock; asynchronous work may overlap training. Never add CPU and GPU times or label this share as slowdown. Show unavailable when timing is unreliable. Keep write/flush time separate. Standard has no scheduled module captures; legacy values are unknown, not zero.

## Implementation checklist (first independently useful release)

- [ ] In `training/sft.py`, record effective optimizer settings including max norm, norm type, enabled state and trainer version for new runs. Verify returned norm semantics for each supported backend. Preserve the existing clipping operation. No second backward pass.
- [ ] Carry optional `grad_norm` and `learning_rate` through `pipeline/contrasts.py`, `comparison_workspace.py` and dashboard `features/contrasts/comparison.ts`. Reuse sparse events and metric projection. Never rewrite old archives, infer a threshold from today's defaults or alias an undocumented field.
- [ ] Distinguish measured clipping, threshold exceedance and unknown. For known pre-clip L2 values count strict exceedances among comparable observed steps; label as exceedances unless actual clipping is verified. Disabled is not unknown. Show sample coverage, units and missing reasons. Do not count validation events twice.
- [ ] Add shared `dashboard/src/features/optimization/GradientTrend.tsx` and pure selectors; integrate `runs/RunDetail.tsx` and `contrasts/Training.tsx`. Reuse theme-aware tooltips, role symbols, linked cursors, independent series toggles and accessible values. Show zero on linear scale; flag omitted zeros on log scale. Keep controls on tab return.
- [ ] Test sparse and repeated events, zero, missing learning rates, mixed thresholds, stale live updates, pair swaps, unequal schedules and both themes. Compare clipped and unclipped tiny CPU examples against the trainer; prove diagnostics do not alter updates.

- [ ] Introduce a strict, lightweight `DiagnosticsConfig` at `training.diagnostics` with Standard as the absent-field behavior. Reject unknown levels. Preserve historical serialization and fingerprints. Test that Standard constructs the unmodified trainer, registers the scalar callback once and allocates no diagnostic buffers.
- [ ] Check a legacy run with absent settings and a new synthetic run with explicit clipping disabled. Verify that saved and live readings agree, including separate validation events at the same step.

- [ ] Establish the offline control and deterministic parity fixture. Record Standard baseline results and limitations. Introduce the read-only summary with explicit unavailable states; PR 02 supplies capture counters and timing.

- [ ] Implement the five-mode contract incrementally. Bind the resolved scalar allowlist to the existing callback and all projections. Test Off with trainer logs containing norms and learning rates; inspect events, Parquet, API, exports and mocked worker payloads for absence. Verify unchanged losses, clipping, optimizer and safety behavior.
- [ ] Add `features/optimization/DiagnosticsSettings.tsx`, Review summary, typed hints and scalar Custom. Test each scalar alone, empty selection, Off after Custom, invalid YAML, keyboard/touch hints, narrow layouts and draft/review round trips.

## Acceptance

Select Off, save and reopen the draft. Review must show zero optional measurements. In a synthetic run expect loss and status but no diagnostic records. Repeat with Standard and Custom learning rate only; confirm the enabled charts and actual serialized fields agree.

Run `make check` and `make web`. With the saved runs above, verify the table, step-2 hover, unknown clipping and Back navigation. With synthetic norms [0, 1, 2] and known threshold 1 expect 1/3 above threshold. A run with only loss stays usable.

**Decision before PR 02:** Do trend and clipping views answer the user question? Stop here if module-level evidence would not change a training decision.

## Verification record

Offline checks at the end of the series: `make check` (350 tests, lint, types and lock) and `make web` (86 tests, types and build) passed. Verified scalar filtering and sparse trend summaries. Historical replay and hover inspection pending. No paid runs. Unchecked items remain acceptance or follow-up work. Human acceptance pending. After explicit acceptance, incorporate this section into the [handbook](../../handbook/README.md) guide on interpreting optimization diagnostics.
