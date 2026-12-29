# Checkpoint 1.2.3 — Statistical interpretation and visualization

**Awaiting acceptance · implementation approved · one PR before [1.2.4](evaluation-observation-integrity.plan.md).** [Roadmap](README.md) · [Existing analysis](statistical-analysis.plan.md) · [UI conventions](dashboard-ui.plan.md#design-system)

**Problem.** The current 36 px strip in EvidencePanels looks detached: only the middle and extremes are labeled, while the actual interval bounds sit in prose. The gain is easy to mistake for a score or a progress indicator.

**Before → after.** Open a completed Fundamentals evaluation. Instead of decoding a floating line, read “SFT gained 9.98 percentage points” above a scaled plot. The dot is the measured change; the whiskers show the reported 95% confidence interval. Immediately below, see how many tasks improved, tied or regressed. No new inference.

## Keep the course protocol fixed

Follow [Unit 2](https://huggingface.co/learn/training-agents-course/en/unit2/evaluate) and the [pinned evaluator](https://github.com/huggingface/training-agents-course/blob/65b2aa74e5b3e6bb1abaea2228ee7cdb3220a4c1/scripts/unit1/evaluate.py). Preserve the existing launcher, revision and checksum. These settings describe the audited course run, not defaults to invent for unknown protocols.

- Same 257 held-out MBPP tasks and harness for both checkpoints in one job. Three stochastic attempts per task per model at temperature 1.0: 771 per model, 1,542 total. No explicit per-attempt generation seed in the course command.
- Score each solution by the fraction of tests passed (including the example). Average attempts within each task, then average the 257 equally weighted SFT-minus-base differences. This is not the percentage of tasks fully solved.
- Keep paired tasks together for the course’s 5,000 bootstrap draws with replacement, seed 0, 95% interval. The seed belongs to resampling, not decoding. Display the sealed report without recomputation. Use its gain, not the subtraction of rounded model scores.
- Interpret uncertainty across similar tasks for this checkpoint pair, assuming representative independent tasks. No claim about retraining, unrelated workloads or production. Keep the test set out of model selection.

## Run detail · proposed layout

Measured example from the saved course report. Geometry below is schematic; the implementation uses one linear scale.

```text
Performance                                           ⓘ
Mean fraction of tests passed                 257 tasks × 3
Base       ███████████████████                     48.51%
Full SFT   ███████████████████████                 58.48%

Gain vs base · SFT − base                            ⓘ
+9.98 pp                       95% CI  +6.10 to +13.82 pp

               Zero  Minimum gain        +9.98
                 ┆    ┊          ├━━━━━━━━━●━━━━━━━━━┤
                 ┆    ┊        +6.10              +13.82
    ──┬──────────┼────┼───────┬────────────┬────────────┬──
     −5          0   +2      +5           +10          +15
     Base better     ←  percentage points  →    SFT better

The interval favors SFT and clears the exploratory +2 pp target.
Course report · paired bootstrap · 5,000 draws · seed 0

Task outcomes · 257 tasks                              ⓘ
[     Improved 94     |       Tied 116       | Worse 47 ]
66.7% of 141 changed tasks improved.
▸ Direction only: exact sign test · p ≈ 0.0000933

Agent reliability · descriptive                       ⓘ
Tool errors · lower is better    Recovery after error · higher is better
Base █████████ 366/771 47.47%    Base ██████ 111/366 30.33%
SFT  ███████   252/771 32.68%    SFT  ████    51/252 20.24%
▸ Turns, tokens, truncations and duration
▸ Methodology and limitations · one checkpoint pair · aggregate only
▸ Statistical settings               [Export Markdown] [Save analysis]
```

### Chart decisions

1. **Model scores.** Keep two directly labeled horizontal bars on one 0–100% scale. Match existing base/SFT tokens across views. No separate model error bars: the interval belongs to the paired gain.
2. **Primary chart: horizontal dot and whiskers.** Replace the strip with a roughly 180–220 px plot, visible axis baseline, 4–7 legible ticks, subtle grid, capped interval, one contrast-outlined dot and a labeled dashed zero line. Place the gain above the dot, the bounds below the caps. Use a padded, rounded domain containing zero, both endpoints and the estimate, with room on both sides of zero. No forced symmetric scale. Label the axis in pp and define percentage points via InfoHint. If labels collide, move values to a keyed row below the plot; never hide them behind hover. Use the actual confidence level. For zero-width intervals retain the marker and a textual range. Never clip negative gains.
3. **Task outcomes.** One stacked count bar with aligned counts and percentages below, not three independently scaled bars. Use labels as well as mint, neutral and coral. Exclude ties only from the changed-task rate and existing two-sided sign test. Explain that this secondary Gradient Gym diagnostic tests direction, not average gain. All ties → no directional test or win rate.
4. **Agent reliability.** Use two aligned pairs of bars on 0–100% scales, stacked on mobile. Error rate = generations with ≥1 tool error / generations. Recovery = generations passing every test despite an error / generations with errors. Derive both from verified counts, not rounded log percentages. Show numerators and denominators. Zero errors → recovery undefined, not 0%. Missing, conflicting or impossible counts → unavailable with reason; preserve the primary comparison. Fewer errors but lower conditional recovery does not prove worse recovery ability: the error cases differ. Keep other metrics in a compact table.
5. **Details on demand.** Keep the original report, Markdown export and existing preview/save workflow reachable. Default to results, not configuration. For aggregate evidence show one short note: “The course saved summary results, not individual task scores or bootstrap draws.” Do not show empty chart tabs. Preserve task tables, bootstrap histograms and subset summaries for eligible local records.

**Interpretation rules.** Lower bound > 0 favors SFT; upper bound < 0 favors base; touching or crossing zero is inconclusive, not equivalence. No interval → scores and gain only, no interval verdict. Preserve diagnostic-only status. A retrospective practical threshold is separate from zero and must not be presented as a prespecified success criterion.

## One gain chart, two optional evidence views

Keep the measured gain and its interval visible above the fold. When evidence exists, stack a distribution above the whiskers on the **same linear x-axis**. Use a compact keyboard-accessible selector only when both views are supported. No additional page or duplicate charts in Robustness; retain the accessible bin counts, task table and subset diagnostics.

| Verified evidence in this response | What the reader sees |
|---|---|
| Aggregate course summary, including the saved run above | Estimate and reported whiskers only. No distribution switch. Outcome counts cannot tell us individual gain magnitudes. |
| Paired tasks and a matching bootstrap histogram | Default to **Bootstrap means**; switch to **Individual tasks**. |
| Paired tasks without a histogram | Individual tasks only. If bootstrap is off, keep the observed mean, omit whiskers and explain why. |

Layout sketch for a task-level report only (not a reconstruction of the course run):

```text
Gain vs base                             Mean gain · CI bounds
[ Bootstrap means | Individual tasks ]                     ⓘ
                 ┆                 ·
                 ┆             ·   ·   ·
                 ┆         ·   ·   ·   ·   ·
                 ┆         ├───────●───────┤   CI of mean
     ────────────┼───────────────────────────────────
               0 pp            SFT − base (pp)
     · [view-specific unit]      ● observed mean gain
```

**Bootstrap means — how uncertain is the mean gain?** Use the existing Python histogram for this exact analysis. Its bounds are already in pp. These are counts, not raw draw coordinates. Stack lavender dots at bin centers with a visible key (e.g. “one dot = 50 draws”). Use one common count unit across bins; show residual counts as proportional partial marks, never round them into whole dots. If too dense or partial marks would be illegible, use exact-height histogram bars instead. Show bin bounds, count and percentage in tooltips and an accessible table. Label the draw count, seed and confidence level from this report. Use the supplied interval, never quantiles inferred from bins. Do not split a bin into inferred tail counts or interpret the share above zero as a p-value.

**Individual tasks — where did performance change?** One lavender dot per task at `100 × task.gain` pp after averaging attempts within each model. Use deterministic vertical stacking only; height has no score meaning. Keep all ties at x = 0. For dense collisions, group identical gains with a labeled count and retain individual rows in the sortable table. Show task ID, both scores and signed difference on focus or hover; no prompt text. Caption: “The whiskers describe uncertainty in the mean, not the spread of individual tasks.”

**Shared display rules.** Keep the observed mean distinct with an outlined large mint dot and capped whiskers below the dots. Extend the axis to all visible values including zero and full bin edges. Relabel ticks when switching scales: individual differences can span −100 to +100 pp. Never stretch a narrow interval to make it look wider; preserve numeric bounds. Use a clear zero line, legible contrast, no fitted curves, random jitter, interpolated observations or placeholder distributions. Switching views changes neither estimates nor analysis settings.

## Decision policy shared by dashboard, CLI and Markdown

Use the paired mean gain as primary. Compare unrounded available bounds (reported precision for course summaries) with zero and the selected nonnegative minimum gain T in pp. Keep the existing two-sided sign test separate. Editing its alpha must not alter the frozen course CI. A threshold chosen after evaluation is exploratory, never a retroactive pass/fail gate.

| Bounds L, U · apply in order | Interpretation | Example at T = 2 pp |
|---|---|---|
| U < 0 | Regression | −8 to −2 |
| L ≤ 0 ≤ U | Inconclusive, not equivalent | −2 to +6 |
| L > T | Gain clears the target | +5 to +12 |
| L > 0 and U ≤ T | Positive; interval at or below target | +0.2 to +1.5 |
| Otherwise | Positive; clearing target uncertain | +0.5 to +4 |

Draw an optional labeled dotted threshold distinct from dashed zero. Include it in the domain when visible; merge coincident markers, use a keyed label row on collision. Hiding the guide does not change the analysis. Retain diagnostic-only and missing-interval overrides. Warn on degenerate intervals; never imply certainty. Label method, confidence, draws, seed, task count, repeated attempts, source and scope. Show “reported” versus “recomputed” explicitly.

## Implementation and boundaries

Extend analysis/evidence.py to parse optional recovery counts from verified course logs. Keep one decision policy in analysis/engine.py and pass its result and metric availability through pipeline/statistics.py to reporting/statistics.py and the typed dashboard response. Preserve existing fields, historical replay and immutable records; version any breaking output change. No new statistical tests, evaluator fingerprint changes, browser resampling or paid jobs.

Extract GainIntervalChart under dashboard/src/features/evaluation/; keep EvidencePanels as composition. Use pure selectors, local view state, the existing ECharts lifecycle and semantic tokens. Clear stale series on run or preview changes. Defer remote observation retention to 1.2.4.

## Implementation and acceptance checklist

- [ ] Verify aggregate and local fixtures against the existing report; preserve rounded scores and the separately reported gain.
- [ ] Implement shared interpretation and recovery parsing. Test both target boundaries, zero target, missing or duplicate lines, invalid counts, no errors and zero recoveries. Check CLI, Markdown, API and React agree on counts, labels and unavailable states.
- [ ] Add threshold guide, reliability bars and limitations. Test overlapping guides, toggling visibility and changing alpha without changing the course interval.
- [ ] Check evidence before plotting: unique complete task IDs and consistent outcome totals, ordered finite bins with nonnegative integer counts summing to the requested draws. Handle a single constant bin. On inconsistent evidence, suppress the affected layer with a reason; never silently repair it.
- [ ] Add tested domain, tick and label placement; implement the gain chart and accessible text equivalent. Update the score and outcome sections, then secondary details.
- [ ] Add the two conditional views. Test fractional task-to-pp conversion, exact bin totals including remainders, tied stacks, extreme gains and disabled bootstrap. An aggregate fixture must never render distribution marks or controls.
- [ ] Cover positive, negative, crossing, touching, tiny, zero-width and missing intervals, non-95% levels, all ties, unavailable telemetry, smoke and switching runs. Verify previews do not save or submit jobs.
- [x] Run make web and make check offline with synthetic fixtures. Record results and limitations here. No GPU or live provider required.
- [ ] Manual: open the saved course evaluation. Confirm the measured values above, no scatter, the +2 pp exploratory marker and both rate denominators. Preview a +7 pp threshold: gain stays positive but clearing the target becomes uncertain. Verify the original report is unchanged and Markdown matches the preview.
- [ ] Manual: switch between views on a local paired evaluation. Match counts and positions to the tables; the estimate and interval must not change. Disable bootstrap, then switch to the course run and verify no stale points remain.
- [ ] Manual: resize to phone width, check Dark/Light/System, reduced motion, keyboard focus, Escape and screen-reader summary. No overlap, clipped labels or color-only meaning.
- [ ] After user acceptance, update docs/handbook/evaluation-analysis.md and the handbook index.

**Open question:** None blocking. Review the chart at narrow widths before accepting the final label placement.

**Verification:** make check (260 tests) and make web (25 tests and production build) passed offline. The responsive chart uses inline SVG for keyboard-focusable marks and exact bin-height bars for dense data. Manual appearance and acceptance pending.
