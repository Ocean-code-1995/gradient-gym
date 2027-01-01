# Checkpoint 1.2.18 · PR 03 — Sampled gradient distributions

**Awaiting acceptance** · Implementation approved; offline verification only. · [Roadmap](../README.md#checkpoint-1218--gradient-and-optimization-diagnostics) · [Shared contracts](../../architecture.md#gradient-and-optimization-diagnostics)

## Problem and outcome

Before: two matrices can have the same RMS but different tails. After: inspect a selected module's signed gradient distribution at measured steps and its changes over time. Depends on [PR 02](02-modules.plan.md). Research or Custom with the relevant measurements, never reconstruct a distribution from a scalar norm.

Example: [−1, −1, 1, 1] and [0, 0, 0, 2] both have RMS 1. Their zero fractions are 0% and 75%. These synthetic examples illustrate shape, not training quality.

## Default ridgeline — Weight matrices with playback

**Which matrices changed together?** Open Training → Gradients → Distributions, or enter from Activity, Evolution or Contribution with the current selection. Start paused. Each row is one matrix at the same optimizer update. Horizontal position shows signed gradient value; ridge height shows normalized frequency. Time moves to a separate horizontal slider. Playback uses recorded histograms, not a new collection pass.

```text
Global gradient norm                 │ step 70
⏮  ◀  [Play]  ▶  ⏭   ───────────────●────────────  70 / 140   [1× ▾]
[Activity | Evolution | Contribution | Distributions]
[Ridgeline | Density | Percentiles | Histogram]
Across [Weight matrices ▾]             Group by [Block ▾]
[All trainable ▾] [All blocks ▾] [Pinned only □] [Zero line ✓]

Block 05                               0
  ★ q_proj                     ▁▂▃▄▅▆▇█▇▆▅▄▃▂▁
    k_proj                          ▁▂▄█▄▂▁
    v_proj                        ▁▂▃▅▆█▆▅▃▂▁
    o_proj                         ▁▂▄▆█▆▄▂▁
    gate_proj                      ▁▂▃▅█▅▃▂▁
    up_proj                     — outside capture scope —
  ★ down_proj                ▁▂▃▄▅▆▇█████▇▆▅▄▃▂▁
Block 06 …                  negative   0   positive → gradient
```

| Across | Each row represents | Playback |
| --- | --- | --- |
| Weight matrices (default) | One tensor in the filtered inventory | All rows advance together |
| Training steps (C) | One capture of the focused matrix | Static history; highlight the selected step |
| Transformer blocks (D) | One block for a fixed family and factor | All blocks advance together |
| Training runs (Compare only) | One role for the same compatible tensor | Exact shared captures only |

- Group by block or module family. Filter by attention, MLP, custom selection, block range or selected blocks. Pin matrices from the heatmap or ridgelines. Keep row order and scroll position stable, with sticky group labels. For LoRA select A or B separately.
- Share one step cursor with Activity and the global norm chart. Scrub, step, jump to first/last, or play at 0.5×, 1× or 2×. Advance one recorded frame at a time, not wall-clock time. Show actual step numbers and gaps. Never tween data, fill missing rows from another step or substitute zero. Label a missing global reading explicitly.
- Lock gradient limits, bin edges and frequency scale across rows and frames during playback. Pause on inspection, filter changes or navigation; stop at the final frame. Respect reduced motion and provide keyboard stepping. Clicking a ridge opens that matrix's histogram at the displayed step.

## C — Ridgelines across training steps

**How did one matrix's distribution change?** A trainable m × n matrix has m × n gradient entries, not m × n histograms. Each ridge summarizes one captured sample of entries from the same tensor at one optimizer step. A narrower ridge can suggest smaller gradients; isolated tails can explain why an RMS spike deserves inspection. Neither pattern proves convergence or instability.

Synthetic wireframes throughout. Open from Activity, Evolution or Contribution. The selected matrix and step set the initial focus.

```text
Training → Gradient diagnostics [Off | Standard | Detailed | Research | Custom]
Research: Detailed + sampled distributions
  ✓ Gradient histograms                                    ⓘ
  ✓ Gradient percentiles                                   ⓘ
  ☐ Include sampled parameter updates (PR 04)              ⓘ
Record every [10] optimizer updates · first and final included
Sampling scope [Selected module families ▾]                 ⓘ
▸ Advanced sampling · up to 4,096 entries per tensor        ⓘ
Estimated capture count and storage bound: …    [Review scope]

Block 05 · q_proj · Reference                              ×
[Ridgeline | Density | Percentiles | Histogram]
Across [Training steps ▾]    [Linear | Symmetric log]  [Zero ✓]
Step 10                ▁▂▄█▄▂▁
     20                 ▁▃█▃▁
     30                ▁▂▄█▄▂▁
     40       — capture missing —
     50                ▁▂▄█▄▂▁
     60            ▁▂▃▄▅▆██▆▅▄▃▂▁
   → 70         ▁▂▃▄▅▆▇██████▇▆▅▄▃▂▁
             negative     0     positive → signed gradient

Histogram detail                              Step ◀ 70 ▶
Share  │        ▃█▆                   signed gradient
       └─────────0────────
RMS        P99 |g|         Exact zero share
full       sampled         full
Pre-clip · 4,096 / 2,097,152 · 32 bins · overflow shown
▸ Bin boundaries, counts and sampling details
```

## D — Ridgelines across transformer blocks

**Is the change local to one block?** Hold run, optimizer step, family and adapter factor fixed. Each row now represents a different block, ordered by depth. Do not pool layers. Distinguish a frozen matrix from one that exists but was outside the recording scope.

```text
Across [Transformer blocks ▾]   [q_proj ▾]   Step ◀ 70 ▶
Block 03             F frozen
      04                ▁▂▄█▄▂▁
    → 05         ▁▂▃▄▅▆▇██████▇▆▅▄▃▂▁
      06                ▁▂▄█▄▂▁
      07             — not captured
            negative       0      positive → signed gradient
[All | Trainable only]    [Inspect block 05 over time]
```

Offer **Across → Training runs** in Compare: fix module and measured step, then show one labeled ridge per role. Require matching pinned base, tensor name and shape, coordinate semantics, factor, sampling scheme, bins and capture phase. Show training setup differences; never silently align nearby steps or equate LoRA factors with dense weights. A frozen counterpart gets a status, not a zero ridge.

## Shared reading rules

- Ridgeline is the default. Stack non-occluding 2D binned profiles with a common signed axis, zero guide and shared vertical scale. No fitted curves, jitter or per-ridge peak scaling. Height means fraction of sampled entries per bin by default. Allow counts for equal sample sizes. For unequal-width bins use equal display slots labeled with their actual ranges, or density per unit width on a numeric axis; never imply area represents probability when it does not. Label transformed axes and tail bins explicitly.
- **Density** maps rows × signed bins to sample share using one color legend. **Percentiles** show sampled P05/P50/P95 as ribbons over measured time, or separate intervals per block/run. These describe gradient values, not confidence intervals. Leave gaps at missed captures. **Histogram** isolates the focused row with bin counts, shares and tails.
- Hover or focus for identity, step, bin bounds, count, sample size and share. Arrow keys move between rows; Enter opens the histogram. Preserve selection when changing the comparison dimension. Escape restores the originating matrix and scroll position.

## Collection preview and educational hints

```text
▾ Available visualizations                                  ⓘ
  ✓ Global dynamics · norm, clipping, learning rate
  ✓ Activity and Evolution · RMS
  ✓ Contribution ranking · all trainable tensors
  ✓ Ridgelines, density and histogram · sampled bins
  ✓ Percentiles · sampled quantiles
  ○ Parameter updates · select update measurements
  ○ Spectrum correlation · needs matched Full SFT RMS and Spectrum scores
```

Example for [seven selected measurements](02-modules.plan.md#recording-controls-and-bounded-overhead). Recompute the preview from the backend policy after edits; mark pending responses and ignore stale ones. List missing prerequisites, not just disabled icons. Eligible does not guarantee successful capture. Off shows no diagnostic views. Standard shows scalar trends; Detailed adds module views. Custom can enable a histogram without RMS or a percentile chart without bins.

| Hint | Hover or focus | Click or tap |
| --- | --- | --- |
| Gradient histograms | See how gradient values spread and change over time. | Enables ridgelines, density and histogram detail. Sampled tails may miss rare extremes. |
| Gradient percentiles | Track the center and tails without scanning every bin. | P05–P95 describes sampled values, not a confidence interval. |
| Sampling scope | Restrict distribution and update samples to selected matrices. | Research still records Detailed reductions across all trainable tensors. |
| Advanced sampling | Trade sample detail for memory and processing time. | The ceiling applies per tensor and capture. Playback adds no collection. |

## Research path and record contract

Extend [PR 02's monitor](02-modules.plan.md#detailed-path-and-class-responsibilities) rather than adding a distribution callback. One observation feeds every ridgeline, density plot and histogram. Playback never touches the trainer.

```text
src/gradient_gym/
  training/diagnostics/
    monitor.py         own stable coordinates per canonical tensor
    distributions.py   pure sampling plan, bin counts and percentiles
    records.py         add immutable GradientDistribution
  artifacts/optimization.py   encode distribution rows alongside statistics
  pipeline/optimization.py    validate compatibility and requested slices
dashboard/src/features/optimization/{DistributionInspector,GradientRidges}.tsx
```

Proposed excerpts. Keep the sampling policy, phase and bin schema version in the enclosing batch. The monitor calls the reduction inside `capture_pre_clip` after any requested full reductions for a present gradient:

```python
@dataclass(frozen=True, slots=True)
class GradientDistribution:
    name: str
    step: int
    population_size: int
    sample_size: int
    bin_edges: tuple[float, ...] | None = None
    counts: tuple[int, ...] | None = None
    underflow: int | None = None
    overflow: int | None = None
    # Unselected fields are omitted when serialized.
    signed_p05_p50_p95: tuple[float, float, float] | None = None
    p99_absolute: float | None = None

# Inside GradientMonitor.capture_pre_clip, with detached g.
if self.policy.distributions and self.in_sampling_scope(name):
    indices = self.coordinates(name, g.shape)
    sample = gather_coordinates(g, indices)
    self.stage(compute_distribution(name, step, sample, g.numel(), self.policy.distributions))
```

Gather only selected entries even for noncontiguous tensors. `compute_distribution` returns a GradientDistribution, not a tensor. For enabled histograms require one more edge than count and `sum(counts) + underflow + overflow == sample_size`. Include exact zeros once in the defined bin; full zero fraction requires separately enabled GradientStatistics. Use the same pending batch and skip policy as Detailed.

```python
# Proposed scoped read after the pipeline verifies the sealed inventory.
reader = ExperimentReader(root_dir=root)
rows = reader.optimization(
    run_id, attempt=attempt, module="model.layers.5.self_attn.q_proj.weight", step=70,
)
```

Resolve by canonical identity in the selected run, never a browser-supplied path. Return recorded summaries only. A missing distribution must not hide available statistics.

## Implementation checklist

- [ ] Add Research configuration, allowlisted module scope and explicit projected cost in setup/review. Include Detailed; default cadence remains first, every tenth and final. Limit scope before launch. Explain that a later inspector cannot recover an uncaptured module.
- [ ] In `training/diagnostics/distributions.py` sample up to 4,096 unique positions per matrix, all positions for smaller tensors. Use an independent deterministic generator keyed by sampling seed and canonical tensor identity, stable across steps. Record algorithm version, seed, population and sample sizes. Never materialize a model-sized index permutation.
- [ ] Test one capture per tensor per scheduled update, coordinate reuse across steps, noncontiguous inputs, immutable record round trips, step/attempt isolation and unavailable slices. Confirm no extra trainer callback, raw gradients or second backward pass.
- [ ] In `artifacts/optimization.py` store only enabled bundles: signed bin edges/counts and overflow counts for histograms; signed percentiles and P99 absolute magnitude for percentiles. Use versioned common symmetric edges with finer resolution near zero, explicit zero and tail handling. Define boundary inclusion and quantile convention. Counts must account for every sampled value. Never silently discard nonfinite values.
- [ ] Persist summaries only. Reject mismatched bin schemas for shared overlays. Use normalized shares for unequal sample sizes. Validate bounds and schema before plotting. Label sampling uncertainty and avoid interpreting a small sample as proof of no outliers.
- [ ] Add `features/optimization/DistributionInspector.tsx` with measured-step navigation, accessible table, keyboard dismissal and restored heatmap focus. Preserve role, layer and step on view changes. No automatic capture, raw tensor download or TensorBoard service.
- [ ] Test the example, all-zero/constant inputs, signed boundaries, extreme tails, sparse steps, deterministic sampling, memory ceiling, raw-value exclusion and unchanged trainer RNG. Compare exact small-tensor counts against an independent CPU reference.

- [ ] Add `GradientRidges.tsx` and shared row selectors under `features/optimization/`. Fetch only the requested scope. Test identical counts across representations, common scales, signed axes, sparse steps, frozen rows, mismatched runs, factor changes and focus restoration.

- [ ] Reuse PR 02's step control in `features/optimization/`. Add matrix grouping, pins and synchronized playback to `GradientRidges.tsx`. Render visible rows only, bound frame prefetch, discard stale responses and stop timers on unmount. Test variable sample sizes, fixed scales, delayed frames and reduced motion.

- [ ] Extend the [recording controls](02-modules.plan.md#recording-controls-and-bounded-overhead) with Research only when supported. Show sampling scope for Research or sampled Custom, explain that sampling bounds histograms but Detailed still scans trainable gradients, and review projected bytes and capture count before submission. Changing playback speed never changes recording.
- [ ] Use the shared bounded transfer and writer queue. Benchmark Research against the [Research target](01-global.plan.md#performance-and-parity-protocol-for-all-four-prs) with recorded scope, cadence, memory, queue losses and parity. Simulate missed frames and verify that the overhead panel and playback agree.

- [ ] Test histogram-only and percentile-only Custom, both together and neither. Assert one shared sample when both are requested, no unwanted reducer, field or chart, and no sampler for scalar-only modes. Verify hint focus, stale preview handling, draft restoration and identical playback from saved bins.

## Acceptance

With synthetic captures at 1, 10, 20 and 23, pin q_proj and down_proj from different blocks. Expect Weight matrices by default. Play advances 1 → 10 → 20 → 23, then stops. If down_proj is absent at 20, its row shows a gap while q_proj updates. Scrub back to 10, regroup by family and inspect a pinned row. Confirm identical bin counts, unchanged axes, retained pins and the same cursor in Activity and the global chart. Switching to Training steps pauses playback.

Run `make check` and `make web`. Follow block 05 / q_proj at step 70 from Evolution → C → D → Histogram. Verify the same focused sample, count totals including tails, and percentile values against the fixture. Switch to a matched run pair and swap roles; the labels and data must swap together. Escape returns to step 70. Unrecorded layers explain why no histogram exists. Validate both themes, keyboard operation and narrow layouts.

**Open gate:** benchmark 32 bins and the proposed sampling ceiling before fixing the format. Prefer a smaller scope over silently dropping measurements. Inspiration: [TensorBoard histograms](https://github.com/tensorflow/tensorboard/blob/master/docs/r1/histograms.md) and [PyTorch SummaryWriter](https://docs.pytorch.org/docs/main/utils/tensorboard.html); no new runtime dependency.

## Verification record

Offline checks at the end of the series: `make check` (350 tests, lint, types and lock) and `make web` (86 tests, types and build) passed. Verified repeatable sampling, zero and tail accounting, and quantiles. Manual playback and GPU performance checks pending. No paid runs. Unchecked items remain acceptance or follow-up work. Human acceptance pending. After explicit acceptance, incorporate this section into the [handbook](../../handbook/README.md) guide on interpreting optimization diagnostics.
