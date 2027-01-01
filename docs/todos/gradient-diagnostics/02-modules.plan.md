# Checkpoint 1.2.18 · PR 02 — Module activity, evolution and contribution

**Awaiting acceptance** · Implementation approved; offline verification only. · [Roadmap](../README.md#checkpoint-1218--gradient-and-optimization-diagnostics) · [Shared contracts](../../architecture.md#gradient-and-optimization-diagnostics)

## Problem and outcome

Before: a global spike cannot be localized. After: scrub a measured update and identify which trainable matrices contributed. A frozen projection is visibly different from a trainable one with zero gradient. Depends on [PR 01](01-global.plan.md). Future instrumented runs only.

## A — Activity heatmap

**Where is the signal at this step?** Each cell summarizes one matrix, not one weight. Use the architecture layout of Spectrum, but encode gradients rather than pretrained spectral scores. All wireframes below are synthetic.

```text
Training setup → Gradient diagnostics [Off | Standard | Detailed | Research | Custom]
Detailed: first, every 10, final · extra compute and storage
Training / Gradients → [Activity] [Evolution] [Contribution]
[All | Trainable only]  [Step | Median | Peak]   [▶ Play]
[Reference | Candidate | Side by side]   [RMS ▾]  Step ◀ 20 ▶
            Attention             MLP
Block     Q   K   V   O       Gate  Up  Down
  00      F   F   ▂   ▅         F    F    F
  01      ▆   F   0   ▂         ▅    —    ▇
  …                  (all recorded blocks)
F frozen   0 measured zero   — unavailable    low ▂ ▅ ▇ high
Selected: block 01 / down_proj → activity across measured steps
LoRA only: [A | B]                         [Table]
```

Use actual architecture names, including non-block tensors in a separate group. For LoRA show frozen base and factors separately. A zero A gradient at initialization can be expected when B starts at zero. Missing gradients are not numerical zeros.

Default to pre-clip gradient RMS. Also offer L2 norm, maximum absolute value and exact zero fraction. Add sampled P99 |g| with PR 03 and sampled relative updates with PR 04 only where recorded. Label the latter as optimizer changes, not gradients. Median and peak summarize the selected statistic over measured steps per cell; show observation count and peak step. Only Step supports playback. Keep a fixed scale while scrubbing, pause on interaction, respect reduced motion and never interpolate.

## B — Evolution heatmap

**When did activity change, and was it localized?** Default module view when history exists. Each column is a scheduled capture, not an epoch. Each row is a matrix. Filter by family to compare depth, or scan every trainable tensor grouped by block in a scrollable grid with pinned labels. Keep block IDs stable when filtering.

```text
[Activity] [Evolution] [Contribution]   [RMS ▾] [All trainable ▾]
Block / matrix         1    10    20    30    40    50    60    70
  04 / q_proj          ▂     ▂     ▂     ▂     —     ▂     ▂     ▂
  05 / q_proj          ▂     ▂     ▂     ▂     —     ▂     ▆     █
  05 / v_proj          ▅     ▅     ▅     ▅     —     ▅     ▅     ▅
  06 / q_proj          ▂     ▂     ▂     ▂     —     ▂     ▂     ▂
                                            Optimizer update →
Focus: 05 / q_proj · 70  [Locate in Activity] [Inspect distribution]
```

A bright column suggests a shared event; a persistent bright row suggests concentrated activity. A dark row does not establish vanishing gradients. Step 40 above is missing, not zero. Show the scheduled cadence and exact step, including irregular final captures. Keep the global trend cursor synchronized at actual measurements only.

## E — Contribution ranking

**Which tensors account for the global norm?** For each unique trainable tensor i at one step, store the full pre-clip sum of squares Sᵢ = Σ g². Display **100 × Sᵢ / Σⱼ Sⱼ**. This is a share of the **squared** L2 norm, not a share of learning, performance or parameter change. Unlike RMS, it intentionally reflects tensor size.

```text
[Activity] [Evolution] [Contribution]                 Step 70
[Matrix | Block | Family]   [Top 3 ▾]   Squared L2 share
05 / q_proj          ████████████       40%
27 / down_proj       █████████          30%
26 / down_proj       ██████             20%
Other trainable      ███                10%
Top 3: 90% · complete inventory        [Show all]
```

Include embeddings, norms and both adapter factors where trained. Sum S before grouping. Filtering, including A/B visibility, must never change the global denominator. Account for hidden contributions in Other. Do not use sampled histograms, rounded RMS or a post-clip norm. If coverage is incomplete, show coverage and withhold global shares. If total energy is zero, display “No nonzero gradients”. Reconcile √ΣS with a comparable logged norm within documented dtype tolerance; flag discrepancies.

## Detailed path and class responsibilities

Add these files to [PR 01](01-global.plan.md). See the [lifecycle contract](../../architecture.md#monitor-lifecycle-and-persistence). Python snippets are proposed excerpts, not installed APIs.

```text
src/gradient_gym/
  training/diagnostics/
    __init__.py     no eager Torch, Transformers or TRL imports
    monitor.py      GradientMonitor — one attempt, one pending step
    callbacks.py    GradientMonitorCallback — event forwarding and sink
    trainer.py      MonitoredSFTTrainer — isolated pre-clip integration
    records.py      frozen GradientStatistics and capture identity
    statistics.py   compute_gradient_statistics — no state or I/O
  artifacts/optimization.py   row validation, batching and Parquet
  pipeline/optimization.py    verified slices for API and comparisons
tests/unit/training/diagnostics/   reductions and lifecycle
tests/integration/                 trainer parity and artifact round trips
```

`SupervisedFineTuning` configures the trainer, not the math. Build one monitor from the resolved configuration and reviewed trainable inventory. Use the same object for the trainer adapter and callback. Keep the writer and optimizer-success probe outside the monitor.

```python
monitor = GradientMonitor(context.recipe.training.diagnostics, inventory)
observer = GradientMonitorCallback(
    monitor, publish=writer.log_optimization, step_applied=step_applied,
)
trainer = MonitoredSFTTrainer(
    monitor=monitor, callbacks=[callback(context.path), observer],
    **trainer_inputs,
)
```

Here `trainer_inputs` contains the ordinary TRL inputs except callbacks. Bind the success probe to the active trainer's accelerator before training. The adapter accepts and stores `monitor`, forwarding ordinary arguments to its superclass. Do not bypass initialization, preflight, selection verification or cancellation.

```python
@dataclass(frozen=True, slots=True)
class GradientStatistics:
    name: str
    step: int
    num_parameters: int
    squared_norm: float | None = None
    rms: float | None = None
    max_absolute: float | None = None
    zero_fraction: float | None = None

# Inside GradientMonitor; validated interval > 0.
def should_capture(self, step: int, total_steps: int) -> bool:
    return step in (1, total_steps) or step % self.config.interval == 0

@torch.no_grad()
def capture_pre_clip(self, model: nn.Module, step: int, total_steps: int) -> None:
    if not self.should_capture(step, total_steps):
        return
    self.begin_pending(step)
    for name, p in model.named_parameters(remove_duplicate=True):
        if not self.in_scope(name):
            continue
        if not p.requires_grad:
            continue  # Frozen status comes from the inventory.
        if p.grad is None:
            self.mark_missing(name)
            continue
        g = p.grad.detach()
        if self.policy.reductions:
            self.stage(compute_gradient_statistics(name, g, step, self.policy.reductions))
```

Read `p.grad` only at the optimizer boundary, never per backward hook. Reduce in bounded chunks with promoted accumulators; batch device transfers rather than synchronizing per scalar. Stage summaries, never references to gradient storage. Join inventory statuses for missing or frozen rows. A measured zero remains a value.

```python
# MonitoredSFTTrainer excerpt: verified unscaled single-device path only.
def _clip_grad_norm(self, model: nn.Module) -> torch.Tensor:
    self.monitor.capture_pre_clip(
        model, self.state.global_step + 1, self.state.max_steps,
    )
    return super()._clip_grad_norm(model)
```

This private method is a candidate integration, not a stable public API. It is bypassed when clipping is disabled. In that case use the pre-optimizer callback only if the unclipped, unscaled boundary is verified; otherwise reject any policy requiring pre-clip diagnostics during review. Never silently substitute post-clip values. Publish only via the [step-end protocol](04-updates.plan.md#optimizer-lifecycle) from this PR onward, even without weight snapshots.

## Recording controls and bounded overhead

Extend [the shared settings panel](01-global.plan.md#five-mode-collection-contract) below Optimization. Detailed enables all four module reductions; Custom allows independent selection. Example below shows the final Custom panel with seven selected measurements, including PR 03 options.

```text
Model → Data → Training → Compute → Review
Gradient diagnostics ⓘ
[Off] [Standard] [Detailed] [Research] [● Custom]
Start from preset [Detailed ▾]                       [Reset]
Global training dynamics
  ☑ Global gradient norm   ⓘ   ☑ Gradient clipping  ⓘ   ☑ Learning rate ⓘ
Module diagnostics
  ☑ Gradient RMS                                         ⓘ
  ☑ Gradient contribution                                ⓘ
  ☐ Maximum absolute gradient                            ⓘ
  ☐ Zero gradient fraction                               ⓘ
Distributions (PR 03)
  ☑ Gradient histograms                                  ⓘ
  ☑ Gradient percentiles                                 ⓘ
Parameter updates (PR 04)
  ☐ Absolute parameter updates                           ⓘ
  ☐ Relative parameter updates                           ⓘ
Recording interval [Every step | 5 | ● 10 | 20 | Custom]   ⓘ
Module scope [All trainable matrices ▾]                   ⓘ
▸ Advanced sampling settings                              ⓘ
7 measurements · estimated storage: … · collection intensity: High
  15 planned captures / 140 updates · additional compute and storage
```

| Right-aligned hint | Short explanation | Expanded example or limitation |
| --- | --- | --- |
| Gradient RMS | Compare typical gradient magnitude across matrices of different sizes. | Activity and Evolution: equal RMS does not imply equal importance. |
| Gradient contribution | Find which matrices dominate the global gradient norm. | A 30% share describes squared norm, not 30% of learning. |
| Maximum absolute gradient | Reveal extremes hidden by averages. | A single outlier can drive the maximum. |
| Zero gradient fraction | Investigate inactive or sparse signals. | Frozen is not zero; an initially zero LoRA factor gradient can be expected. |
| Recording interval | Balance time resolution against overhead. | Every tenth update may miss a brief spike. |
| Module scope | Choose which trainable tensors to inspect. | A subset cannot establish global contribution. |
| Collection intensity | Anticipate work from scans, sampling and cadence. | Qualitative estimate, not a runtime or price guarantee. |

Custom scope limits module work to selected trainable families or tensors. Contribution requires the full trainable inventory: show a validation message and offer “Use all trainable matrices” or “Deselect contribution”. Never silently widen collection. In Detailed the scope is all trainable; Research may narrow only its sampling scope. Share one transient sum of squares for RMS and contribution; persist squared sums only for contribution and omit unchecked fields from serialized records. No exact reductions for a sampling-only policy. Activity/Evolution offer only recorded compatible metrics. Scalar-only Custom skips the monitor entirely.

Use one labeled radio group and a positive integer interval for module captures only. Show backend-resolved counts, not epoch counts: for 140 updates, intervals 1, 5, 10 and 20 give 140, 29, 15 and 8 distinct scheduled captures. Unknown schedules stay unknown. Apply scalar choices independently of module cadence. Preserve mode and applicable settings in drafts and YAML. Revalidate on compute changes, invalidate stale reviews and explain unsupported selections without silently downgrading. Smoke is synthetic; never suggest it collects real gradients.

Batch reductions on device; avoid per-tensor `.item()`, full-sized temporary copies and repeated device synchronization. Transfer compact results in bounded batches. Keep file writes and remote publication off the optimizer path: use a byte- and count-limited queue with a single writer, no dependency on a connected dashboard. On saturation drop the optional batch as a unit, record affected steps and surface incomplete diagnostics. Never drop core training events. Bound shutdown drain time, report unfinished writes and seal only confirmed rows before manifest finalization.

Track planned, persisted, pending, skipped, failed and dropped captures separately, plus bytes and collection timing. Use monotonic host timing for CPU work and deferred device events where supported. Never synchronize per matrix just to measure overhead. Follow the [shared measurement protocol](01-global.plan.md#performance-and-parity-protocol-for-all-four-prs).

## Implementation checklist

- [ ] Extend strict recipe, resolved profile, draft, review and worker receipt with the opt-in level, cadence, collection scope and version. Preserve existing recipe identity for historical replay. Reject unsupported distributed, sharded or scaled paths before submission. Standard must not allocate module buffers.
- [ ] Implement the monitor, records, pure reductions and thin adapters under `training/diagnostics/`. Verify callback order against the lock: [on_pre_optimizer_step](https://huggingface.co/docs/transformers/main_classes/callback) is **after** clipping. Test enabled and disabled clipping, no double unscale or clipping, accumulation including short windows, coincident first/final updates, preflight exclusion, step offsets, skipped steps and cleanup on error.
- [ ] Extend ExperimentWriter and ExperimentReader with the proposed bounded write/read methods. Ensure only applied steps reach storage, including during retry. Test no training → pipeline dependency or eager trainer imports. No additional reader/writer class or custom training loop.
- [ ] Match unique tensors by reviewed inventory, canonical name, shape, strategy and adapter factor. Retain aliases without counting tied weights twice. Distinguish frozen, missing, measured and unsupported. Keep existing connectivity and nonfinite checks authoritative.
- [ ] For enabled reductions compute RMS = sqrt(sum(g²)/N), maximum absolute gradient and exact zero fraction using bounded higher-precision reductions. Record count N; omit unselected outputs. Example: [0, −3, 4, 0] → RMS 2.5, peak 4, zeros 50%. Pool sums and counts when aggregating, never average incompatible modules. RMS adjusts for size, not parameterization.
- [ ] Build `artifacts/optimization.py` for bounded versioned rows and `pipeline/optimization.py` for root-scoped reads. Exercise local and simulated HF worker transfer, deduplication, integrity, partial sync and finalization per shared contracts. Do not use hardware polling to read model tensors.
- [ ] Add `features/optimization/ModuleHeatmap.tsx` and accessible inspector. Reuse Spectrum layout and labels, separate numerical scales. Offer keyboard cell navigation, real measured steps, common color domains for comparable pairs, independently labeled incompatible views, focus restoration and a tabular fallback.
- [ ] Test tiny Full, selective and LoRA runs, tied tensors, disconnected inputs, delayed telemetry, cancellation and deterministic parity with diagnostics off. Measure runtime, peak memory and artifact growth against Off.

- [ ] Extend the summaries with S and scope completeness. Implement `ModuleEvolution.tsx` and `GradientContribution.tsx` beside `ModuleHeatmap.tsx`. Share measured step, role, tensor and filter state across views. Selecting a ranked group expands its members. A matrix opens [PR 03's inspector](03-distributions.plan.md) only with captured data.
- [ ] Test keyboard playback controls, fixed legends, scrollable all-matrix mode, missed captures, peak/median, and contribution reconciliation including tied weights, non-block tensors, partial coverage and all-zero input.

- [ ] Wire the level and conditional interval through Training, draft, Compute validation, Review and worker receipt. Test keyboard selection, stale reviews, invalid cadence, saved settings, both themes and single-step capture deduplication.
- [ ] Exercise slow and failed writers, queue overflow, disconnected dashboard, cancellation and bounded flush. Reconcile observed counters with sealed rows. Test deterministic parity and report Detailed against the <3% target, including peak memory and storage.

- [ ] Test individual module toggles and shared intermediates with operation spies and serialized rows. Confirm partial scope cannot produce global shares, disabled reducers never run, preset copies reset cleanly and hints are keyboard accessible. Include the resolved selection, cadence, scope, intensity and storage estimate in Review.

## Acceptance

Run `make check` and `make web`. Inspect synthetic step 20; switch A/B, navigate by keyboard, swap models and verify labels, units and missing states. A 23-update run at cadence 10 records 1, 10, 20, 23 only. A historical run shows “Module diagnostics not recorded”.

For B, locate block 05 at step 70 and return to A without changing the selected matrix. For E, use sums [40, 30, 20, 10]; expect global norm 10, Top 3 = 90%, Other = 10%. Filter out the largest tensor and confirm the next still contributes 30%. Remove a measurement: no global percentage.

**Open gate:** establish a measured overhead budget before enabling Detailed on any additional backend. If pre-clip capture cannot be verified, keep that backend unsupported.

## Verification record

Offline checks at the end of the series: `make check` (350 tests, lint, types and lock) and `make web` (86 tests, types and build) passed. Verified CPU pre-clip statistics, tied parameters and sealed readback. Live provider transfer and device overhead are unverified. No paid runs. Unchecked items remain acceptance or follow-up work. Human acceptance pending. After explicit acceptance, incorporate this section into the [handbook](../../handbook/README.md) guide on interpreting optimization diagnostics.
