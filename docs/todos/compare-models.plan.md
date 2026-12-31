# Checkpoint 1.2.17 — Compare models

**Awaiting manual acceptance · implemented locally across six work packages.** [Roadmap](README.md#checkpoint-1217--compare-models) · [Architecture](../architecture.md#model-comparison-workspace) · [Statistical evaluation](../statistical-evaluation.md)

## Problem and intended result

**Before:** Compare and Experiment Explorer share a screen. Selecting two training records gives loss curves labeled by short IDs and “No completed evaluation”. The successful paired replay opens under Evaluation, but choosing it in generic contrasts can report “Damaged or incompatible evidence”.

**After:** Select two checkpoints once. Compare shows how they trained, what they solved, how certain the observed difference is, and what each cost. It links to the verified evaluation and original runs. A user should be able to answer “Is the extra memory worth it?” without finding a scoring replay by ID.

**Boundary:** Read existing local evidence. No new training, random control, generation, rescoring, downloads, paid jobs, model publication, new training methods or automatic artifact changes. Retain standalone Evaluation, Experiment Explorer, existing deep links and the multi-run analysis for 2–32 runs. No composite winner. No new database or chart library.

## Reference case and visual conventions

Measured example: independent Development runs from the same pinned Qwen3-0.6B, grouped MBPP 80/20, seed 42, AdamW 1e−5, two epochs, effective batch 16. Standard MBPP covers 257 tasks × 3 attempts per model. Use these observations for manual verification, **not** as defaults, test dependencies or generated data. Wireframes illustrate layout, not plotted samples. Values are rounded after computing differences.

| Measure | Reference · Spectrum 25% | Candidate · Full SFT |
|---|---:|---:|
| Trainable parameters | 265,682,944 (44.6%) | 596,049,920 (100%) |
| Mean training loss | 0.4001 | 0.3576 |
| Final validation loss | 0.3665 | 0.3306 |
| Peak training memory (GiB) | 7.63 | 9.33 |
| Training seconds | 599.2 | 622.0 |
| Mean fraction of tests passed | 33.12% | 33.72% |
| Fully correct attempts | 196/771 | 198/771 |
| Tasks solved at least once | 92/257 | 95/257 |

- Always lead with actual model name, then objective, weight strategy, profile and seed when available. Follow with the revision or short ID for disambiguation. Never infer strategy from a run name. Distinguish selection target (25%) from actual trainable share (44.6%).
- Blue **R · Reference** and orange **C · Candidate** across every pair view; use text and distinct marker shapes in addition to color. Solid training lines; dashed validation guides with diamonds at measurements only. Reserve green/red for improved/regressed, neutral for ties, a labeled dash for missing values and purple dashes for the practical threshold.
- Use direct labels, units, ↑/↓ where direction is unambiguous, keyboard-operable legends, synchronized hover/focus readouts, exact values in an accessible table, and InfoHint definitions. Never let a hidden series change a statistic. Preserve readable contrast in light/dark themes, reduced motion and stacked mobile layouts.
- Signed differences always mean **candidate minus reference**. Interpret lower-is-better metrics accordingly. Distinguish percentage points (pp) from relative percentages; no relative change from a zero baseline.

## Ownership and data flow

```mermaid
flowchart LR
  A[Checkpoint selectors + output root] --> B[Resolve verified model identities]
  B --> C[Training records and resource samples]
  B --> D[Find sealed direct evaluations and replays]
  D --> E{Evidence available?}
  E -->|Paired| F[Verified task rows and optional diagnostics]
  E -->|Aggregate| G[Reported summaries only]
  E -->|Missing or incompatible| H[Explain and link to Evaluation setup]
  F --> I[Python paired analysis]
  C --> J[Compare workspace]
  I --> J
  G --> J
  H --> J
```

Proposed layout; extend existing files where possible. Names indicate responsibilities, not mandatory abstractions.

```text
src/gradient_gym/
  pipeline/
    comparison_workspace.py        resolve pair, eligible evidence and section status
    contrasts.py                    reuse training metrics; retain multi-run comparisons
    evidence.py, observations.py    verified lineage and paired attempts
    failure_analysis.py             verified outcome joins
    statistics.py                   common analysis entry point
  analysis/
    engine.py, settings.py          paired draws, tests and interpretation
    solvability.py                  binary task summary and exact McNemar
  artifacts/telemetry.py            existing measured hardware samples
  api/app.py                        thin read-only comparison endpoint
dashboard/src/
  app/{AppShell,Navigation}.tsx     Compare route independent of Explorer
  features/contrasts/
    Workspace.tsx, PairHeader.tsx, ComparisonTabs.tsx, Overview.tsx
    comparison.ts, useComparison.ts  Zod contracts and request lifecycle
    Charts.tsx, LossComparison.tsx, ResourceComparison.tsx, ConfigDiff.tsx
    CompareRuns.tsx                 retained advanced multi-run view
  features/evaluation/
    Analysis.tsx, EvidencePanels.tsx, GainIntervalChart.tsx
    TaskScatter.tsx, Solvability.tsx, RobustnessPlot.tsx
    FailureBreakdown.tsx, TransitionMatrix.tsx
  features/runs/                    reuse resource selectors and sparse loss projection
tests/unit/                         contrasts, statistics, solvability
tests/integration/                  workspace API, replay and isolation fixtures
dashboard/src/features/             colocated component and selector tests
```

Python resolves evidence, denominators, orientation and statistical results. React renders those values and owns display state. Reuse the same analysis components and settings in standalone Evaluation. Avoid changing the scoring fingerprint for presentation work.

## Navigation and layout

Keep the [dashboard design system](dashboard-ui.plan.md#design-system) and **one global sidebar**. Compare is one workspace with seven peer views, not a sequence. Sticky horizontal tabs preserve chart width. No nested sidebar, numbered steps or Next buttons. Training keeps its guided steps.

| Tab | Question | Primary content |
|---|---|---|
| Overview | What changed? | Linked previews of loss, scores and paired gain |
| Training | How did learning differ? | Combined or separate loss curves |
| Performance | Which tasks did each model solve? | Score bars, paired scatter and solvability matrix |
| Statistics | How uncertain is the difference? | Paired interval, distributions, tests and subset sensitivity |
| Diagnostics | What failed or changed? | Outcome bars, transition matrix and filtered attempts |
| Resources | What did each run consume? | Four synchronized hardware charts, time and estimated cost |
| Configuration | What settings differed? | Differences-first table and expandable provenance |

Show only the selected panel. Aim to fit its main comparison in one desktop viewport without clipping at zoom. Use smaller segmented controls inside charts for alternate views, drawers for task details and disclosures for methodology. The wireframes below show separate panels, not a continuous report.

## PR 01 — Pair selection and recovered evidence

```text
Gradient Gym   │ Compare models                                      [Advanced · Compare runs]
Training       │ ● R · Qwen3-0.6B                  [⇄ Swap]   ◆ C · Qwen3-0.6B
Evaluation     │ SFT · Spectrum 25%                            SFT · Full weights
Models         │ Development · Seed 42 [Change ▾]              Development · Seed 42 [Change ▾]
▸ Compare      │ Same base ✓   Dataset ✓   Split ✓   Objective ✓   Evaluation: matched
Experiments    │ Evidence [Standard MBPP · scoring replay · 257 × 3 ▾]            [Open source]
               │ Overview   Training   Performance   Statistics   Diagnostics   Resources   Configuration
               │ ━━━━━━━━
               │ [Overview panel only]

Scrolled · sticky beneath the app header
● R Qwen3-0.6B · Spectrum 25%   ⇄   ◆ C Qwen3-0.6B · Full SFT     [Edit comparison]
Overview   Training   Performance   Statistics   Diagnostics   Resources   Configuration
                                    ━━━━━━━━━━
[Statistics panel only]

Narrow · menu opens the existing app drawer
[☰]  R Spectrum 25%  ⇄  C Full SFT    [Edit]
 ‹  Performance   Statistics   Diagnostics  ›
                  ━━━━━━━━━━
[One column of charts; only the tab strip scrolls sideways]
```

- [ ] Build the shared header and tabs first. Default to Overview. Compact selectors on scroll, keeping roles and distinguishing model labels visible. Edit restores selectors without clearing the pair. Keep focused controls visible below the sticky region.
- [ ] Use a labeled horizontal tablist, associated tabpanels, selected state, visible focus and a mint underline. Left/Right and Home/End move focus; Enter/Space activates. Tab moves into panel content. Support touch and reveal focused tabs in one non-wrapping overflow row.
- [ ] Give each view a stable URL with safe root, ordered checkpoint and evidence IDs when known. Restore on reload and Back/Forward. Unknown tabs fall back to Overview; unavailable evidence explains the gap in place. Never put paths, tokens or task text in URLs.
- [ ] Keep pair, evidence, filters, analysis settings and per-view controls above transient panels. Tab switches must not resolve the pair again or reset controls. Invalidate dependent state on root, pair or evidence changes. Test history, focus, compact header and overflow with offline fixtures.
- [x] Give Compare its own route. Allow selecting a pinned original base or a trained checkpoint, including saved local/private model identities without fetching weights. Reject self-comparisons by identity; support same-name distinct revisions and future methods. Separate training comparability from benchmark eligibility.
- [ ] Add a read-only, root-scoped pair lookup, e.g. POST /api/comparisons/resolve with reference, candidate and optional evaluation ID. Return versioned identities, match reasons, source links and independent panel availability. Parse strictly, preserve nulls and distinguish unavailable, incompatible, damaged, aggregate and paired. Never accept browser paths or serve raw programs. Scope caches to root, pair, orientation, evidence fingerprint and analysis settings; discard stale responses.
- [x] Discover saved comparisons by **both** pinned identities, not labels, common experiment group or candidate alone. Auto-open a unique compatible result; if several qualify show date, protocol, profile, scorer and status for explicit choice. If none qualify, offer **Set up evaluation** with the pair prefilled, never submission. Preserve inspectable training data when quality evidence is absent.
- [x] Fix recovery handling in the shared evidence reader. A standalone scoring replay can own its evaluation folder while its parent is the candidate training run. Verify the sealed run, evaluation link, child inventory, original generation link and receipt digest, both revisions, task/seed coverage, scoring protocol and allowed recorded scorer migration. Compare the sealed scoring design to the validated generation design plus authorized change, not raw equality or a blanket software-field exemption. Historical reads must not depend on retained answers or today's scorer. Reject unrelated parents, tampering and incompatible versions.
- [x] Prefer one directly paired report, including reversed orientation. Do not subtract two gains over base or combine different protocols. Keep existing strict multi-run compatibility rules. Swap roles, labels, counts, matrices, direction, statistics and threshold interpretation together without mutating source evidence. Keep sources identifiable.
- [ ] Test direct, reversed and recovered cases, multiple matches, different roots, missing model files, unsupported aggregate reversals, changed revision/test counts and corrupted evidence. Verify no provider or execution calls. Reproduce the old replay rejection in a synthetic fixture before fixing it.

## PR 02 — Overview and training

```text
Overview
MBPP score ↑            Final validation loss ↓     Peak training GiB ↓
R 33.12%  C 33.72%      R 0.3665  C 0.3306          R 7.63  C 9.33
Δ +0.61 pp              Δ −0.0358                   Δ +1.70 GiB
Inconclusive · 95% paired CI [−1.38, +2.55] pp · permutation p = 0.564
Trainable parameters     Training time              HF estimate, not invoice
R 265.7M  C 596.0M       R 599 s  C 622 s           R ~$0.54  C ~$0.54
[Validation → Training]   [Scores → Performance]    [Paired gain → Statistics]
```

```text

Training        [Combined | Separate] [Both | Training | Validation] [Reset zoom]
R ━ Spectrum train   R ◆┄ Spectrum validation   C ━ Full train   C ◆┄ Full validation
Combined: loss ↑ numeric axis / optimizer update →     [Smoothing: off]
Separate: [Training · R vs C]             [Validation · R vs C]
Focus · update 100                       R Spectrum       C Full SFT
Training                                     0.2882           0.2534
Validation                                   0.3668           0.3307
```

- [ ] Open each preview in its corresponding tab with the same evidence. Verify Back returns to Overview. Keep layout and series choices local to Training; restore them on return.
- [x] Reuse compact performance, loss and interval panels with links to detail tabs. Mark estimates and absent measurements; base models need no fictitious training record.
- [ ] Extend the existing four-series overlay with model-aware names, independent toggles, shared step crosshair, zoom/reset and synchronized separate panels. Show actual measurements only, including step zero when present. Never interpolate tooltip values, carry forward sparse validation, invent baselines or extend shorter runs. Label smoothing window and preserve raw data for summaries.
- [ ] Show mean training loss separately from the last step, best and final validation with step numbers, and available baseline duration. Explain differing evaluation cadence and avoid comparing different objectives or validation populations as equivalent. For incompatible loss definitions use separate labeled panels and suppress numeric deltas.
- [ ] Test sparse and unequal schedules, zero loss, missing baselines, filters, accessible tooltips and incompatible objectives. In the example, only Full SFT has step-zero validation (0.6644).

## PR 03 — Performance, paired tasks and solvability

```text
Performance ↑                R Spectrum     C Full SFT      [Counts | Rates]
Mean test fraction            33.12%         33.72%          paired bars
Fully correct attempts        196/771        198/771         paired bars
Solved at least once           92/257         95/257         paired bars

[Task scores | Success frequency]                 Inspect selection in drawer →
Mean score per task                           Solved at least once in 3 attempts
C 1 ┤   above = C better   /                  R rows × C columns   Yes    No
    │     ●             /                     Yes                   85     7
    │                /    ○                   No                    10   155
  0 └────────────────────── R
    0                      1                  [Inspect selected tasks]
47 improved | 169 tied | 41 regressed         [Reset filters]
```

- [x] Use grouped horizontal bars with shared scales and explicit denominators. For Standard, average passed/total over attempts within each task, then equally weight tasks. Distinguish this from fully correct attempts and binary task success. Show how often tasks pass 0, 1, 2 or 3 times for this example; adapt to the recorded attempt budget.
- [ ] Switch the scatter to success frequency without leaving Performance. Open the inspection drawer from either chart or the matrix; Escape closes it and restores trigger focus, filters and position.
- [ ] Plot R on x, C on y with equal scales and a diagonal. Aggregate identical score pairs into count-labeled bubbles scaled by area; no jitter or simulated points. Use exact score fractions for ties. Link bubbles, outcome segments and solvability cells to a sortable task table and paired attempt drill-down. Filters must not silently recompute the headline inference.
- [ ] Test axis reversal, overlapping points, variable test counts, all ties, missing rows, keyboard selection and denominators. Reconcile 257 tasks, 771 attempts per model and 1,542 rows. Hide unsupported task panels for summary-only evidence.

## PR 04 — Statistical analysis and distributions

```text
Paired gain · Full SFT minus Spectrum                     Inconclusive
                      No change             Minimum useful gain
                          │                        ┆
        ├─────────────────┼──────●─────────────────┆──────┤
      −1.38               0    +0.61              +2    +2.55 pp
   ← Spectrum better                                  Full SFT better →
[✓ Show minimum gain] [Statistical settings & save] [Export Markdown]

Bootstrap analysis
[Model distributions | Paired differences | Task scores]
R mean 33.12%   [95% whisker]      ┐ same performance axis
C mean 33.72%   [95% whisker]      ┘ endpoints computed from draws
[Overlapping histograms] or [Paired gain histogram] or [Task dot stacks]

▸ Statistical tests     ▸ Methodology
▾ Subset sensitivity     Central 95% of subset draws, not confidence intervals
Tasks                  Range (pp)       Median       Positive draws
 51   ├──────●────┤    −3.27 to +4.36    +0.65          61.6%
103     ├────●───┤     −1.83 to +3.02    +0.54          67.5%
154       ├──●──┤      −1.01 to +2.16    +0.58          76.5%
206         ├●─┤       −0.32 to +1.56    +0.59          88.6%
```

- [ ] Keep the interval above the local distribution switcher. Switching plots must not change the Statistics URL or resample evidence. Verify settings survive a round trip to Performance.
- [ ] Keep the paired difference primary. Extend the existing interval graphic with actual model names, explicit orientation, observed gain, both bounds, labeled zero and a separately labeled, configurable minimum useful gain. Use one source of settings across Compare and Evaluation (current retrospective default +2 pp; replace the conflicting Compare default). Explain that a CI crossing zero is inconclusive, not evidence of equivalence. Distinguish observed gain above target from lower bound above target.
- [x] Extend the Python bootstrap loop: for each of 5,000 seeded draws sample N task indices with replacement from N matched tasks. Use **the same indices** for both models. Calculate both task means and their paired difference per draw. Preserve the current paired estimator, seed, bounds and reproducibility. Render individual 95% whiskers and overlapping translucent histograms with identical bins and axes; compute actual endpoints, never infer from the gain CI. Model-interval overlap is not a test.
- [ ] Preserve actual paired-difference histogram and individual-task dots with counts. Distinguish spread of individual tasks from uncertainty in their mean. Replace robustness text with aligned median/range plots and accessible values for 20/40/60/80% distinct task subsets without replacement. Label these exploratory stability checks. No artificial draws from aggregate evidence.
- [ ] Show two-sided paired permutation (10,000 swaps, p ≈ 0.564), exact sign (exclude ties, p ≈ 0.594) and secondary exact McNemar for solved-at-least-once (7 vs 10 discordant tasks, p ≈ 0.629). Describe each null, α = 0.05, test direction and the common attempt budget. Treat secondary tests as exploratory, never pick the smallest p-value. If no discordant pairs, explain why the directional test is uninformative. One checkpoint per strategy cannot resolve training-seed variation.
- [ ] Test fixed-seed parity with standalone reports, paired resampling, histogram totals, all ties, swap symmetry, zero-denominator relative changes, settings edits and no raw-task reconstruction. Keep exports consistent with displayed orientation and preserve original immutable reports.

## PR 05 — Failure diagnostics and inspection

```text
Attempt outcomes · 771 per model                   [Counts | Percentages]
Grouped horizontal bars                   R Spectrum          C Full SFT
All tests passed                              196                 198
Incorrect tests                               348                 322
Runtime exception                             210                 212
Syntax error                                   12                  28
Format failure                                  2                   6
Timeout                                         3                   4
Confirmed memory limit                          0                   1

Outcome transitions · R rows → C columns      [Counts | Row %]
                Pass   Incorrect   Runtime   Syntax   …   Total
Pass             [cells from paired observations]           196
Incorrect                                                   348
…                                              [Clear selection]
[All | Improvements | Regressions | Both failed]       [Reset]
Attempt drawer › Task 131 · Attempt 2 › Inspect test counts and phase
```

- [ ] Extend FailureBreakdown with model-aware grouped bars and exact counts, including unknown and confirmed memory-limit outcomes. Distinguish absent diagnostics from measured zero. Preserve partial test counts and failed phase. Infrastructure failure is not a model outcome.
- [ ] Build transitions only with complete verified diagnostics matched by task, attempt and seed under the same protocol. Require one outcome per role per key. Show totals, support row percentages, label empty rows, and reconcile margins against bars. Treat transitions as descriptive, not causal. Never infer them from marginal counts or assume identical programs.
- [ ] Share the task drawer with Performance. Define improvements and regressions by paired test fraction; show both failed as a separate overlapping filter, not an exclusive outcome. Test filter restoration between tabs.
- [ ] Link bars and matrix cells to paired attempts with explicit role filters and reset. Reuse existing authenticated, opt-in, expiring plain-text preview controls only where allowed; never expose recovery bytes or embed answers in API summaries, exports or logs.
- [ ] Test repeated attempts, duplicate or unmatched seeds, reversed roles, absent/reused evidence, expired previews, deletion and safe rendering. Verify the recorded Full SFT memory-limit case is visible without private answers.

## PR 06 — Resources, configuration and integration

```text
Resources   [Elapsed | Normalized progress] [Entire job | Training only]
R Spectrum ━   C Full SFT ━                    [Peak | Average]
[GPU utilization % · R/C]     [GPU memory GiB · R/C]
[CPU utilization % · R/C]     [System RAM GiB · R/C]
Selected time: actual timestamp, available samples, units and coverage
Advanced · Compare runs › [X: training seconds] [Y: quality] [Scatter]
```

```text

Configuration                           [✓ Differences only]
Setting                         R Spectrum                  C Full SFT
Strategy                        Spectrum                    Full
Trainable share                 44.6%                       100%
Step-zero validation            Not recorded                Yes
▸ Dataset & split  ▸ Revisions  ▸ Selection  ▸ Software  ▸ Evaluation protocol
```

- [ ] Keep Resources and Configuration separate. Restore time alignment and Differences only independently. Resize charts after panel activation and dispose hidden chart instances without losing display settings.
- [ ] Reuse telemetry selectors for four synchronized small multiples, two model traces each. Align elapsed time from each run's actual start; normalize only with known duration. Use training-only windows only with reliable phase boundaries. Expose sample coverage, gaps, averaging method, peaks and averages. Do not interpolate missing telemetry, treat absent samples as zero, or confuse sampled GPU usage with allocator peaks. Clearly label GiB vs GB and hardware differences.
- [ ] Retain configurable multi-run efficiency scatter and omitted-point counts under Advanced. Show estimates separately from invoiced costs, separating training, evaluation, selection and baseline overhead where measured. Do not charge the same shared evaluation twice.
- [ ] Extend configuration diff with pinned base, parent lineage, strategy, seed, optimizer, batch, schedule, split assignments/fingerprints, tokenizer/template, precision, runtime, adapters, scoring versions and evaluation provenance. Default to differences only, distinguish unknown from changed, allow expanding identical values. Redact secrets and machine paths.
- [ ] Test missing/uneven samples, unit conversions, phase boundaries, role swaps, route restoration, sparse historical records, narrow layouts, keyboard and screen-reader navigation, themes, chart resize/disposal and stale replies. Verify legacy Explorer, standalone analysis, recovery and evaluation launch guards still work.

## Verification and acceptance

Each PR builds on the preceding merged revision. Run **make check** and **make web** with synthetic fixtures before merge. Include regression coverage in the owning PR; CI must not need private runs, networked inference or local Docker. Record checks separately from manual acceptance.

- [ ] Verify one global sidebar and seven horizontal tabs. Scroll to compact the header; edit and return without losing the pair. Check desktop, narrow touch, 200% zoom and both themes: one tab row, visible active indicator, no page-width overflow or obscured focus.
- [ ] Navigate by keyboard from Overview to Statistics, change distribution and threshold, inspect a filtered task in Diagnostics, then return. Expect retained settings, filters and focus on drawer dismissal. Reload a copied Statistics link and use browser history; verify the same ordered pair, evidence and view where available.
- [ ] Open Compare with saved Development checkpoints. Expect a discoverable verified replay, both model names, six common validation steps and no submission. Select the older aggregate fixture; unsupported panels explain missing evidence.
- [x] Verify the example gain is +0.61 pp from unrounded means, not +0.60 from displayed labels. Swap roles: expect −0.61 pp, CI [−2.55, +1.38], 41 improved and 47 regressed. The positive adoption threshold stays oriented toward the new candidate. Reverse again to reproduce the original.
- [ ] Inspect paired tasks, failures and statistics. Model interval endpoints must be derived from stored observations. Check all table counts against source reports; hide one series without changing inference.
- [ ] Compare unrelated objectives, a base without training data and an incomplete run. Expect specific availability explanations, no false zeroes, no silent cross-run stitching. Change output root and verify prior evidence clears. Verify no automatic job, scoring, download or export.
- [ ] Confirm dashboard usability manually before promoting to the [handbook](../handbook/README.md) as a Compare saved models guide.

**Open questions:** none blocking the draft. Proposed defaults: Overview first, combined loss view, paired-difference statistics, counts for diagnostics and elapsed job time for telemetry. Revisit only after reviewing the implemented workspace.

**Verification record:** `make check` passed (335 tests, Ruff, mypy, offline lock); `make web` passed (80 tests, TypeScript, Vite). Offline replay of the saved Development pair in both directions reproduced the gain and bounds above. The dashboard schema accepted 771 matched attempts and 5,000 draws per arm. All seven panels rendered as static markup. No generation, remote jobs or rescoring.

**Manual acceptance pending:** verify interactive charts, sticky behavior, touch, narrow screens, keyboard focus and both themes in a browser. The archived Full SFT run has an allocator peak but no saved hardware series. Compare shows the first host and GPU only; private answer controls remain in the original evaluation. Open checklist items still require verification. No PRs or commits created.
