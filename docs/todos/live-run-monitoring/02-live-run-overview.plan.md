# 1.2.12 · PR 02 — Live Run Overview

**Awaiting manual acceptance** · After [PR 01](01-status-and-lifecycle.plan.md) · [Architecture](../../architecture.md#live-run-monitoring) · [Roadmap](../README.md#checkpoint-1212--live-run-monitoring-and-execution-transparency)

## Problem and outcome

Before: someone waiting on a submitted training job must interpret provider labels and search the timeline for progress. After: the first screen answers “What is happening? Is the information current? What comes next?” without opening logs. Use the existing Run Detail page, not a second job page. No new polling, training settings, price rules or chart implementations.

```mermaid
flowchart TD
  R[Validated run and ordered history] --> P[Pure overview selector]
  H[Sync health and clock] --> P
  P --> C[Current operation and next action]
  P --> T[Phase strip and measured durations]
  P --> M[Step and sparse metric summary]
  C --> D[Existing job actions and details]
```

## Wireframes

Synthetic examples below are independent snapshots. Show actual run name, strategy, selected GPU and provider link. Identify requested vs reported hardware. Reuse the existing cost disclaimer and cancellation safeguards.

### A · Before worker startup

```text
SFT · Spectrum 25% · Seed 42                    ● Live · synced 3s ago
Waiting for requested hardware                           A100 · 80 GB
Hugging Face will start the job when capacity becomes available.
Queue 03:23     Runtime —     Start time unknown
✓ Submitted   ◉ Hardware   ○ Setup   ○ Data   ○ Model   ○ Train   ○ Save
[Open HF job ↗]                                      [Cancel job]
```

If the reason is unknown show “Scheduling”. On provider start without events show “Running · Waiting for first worker report”. Do not display a zero loss, an idle GPU or a made-up completion percentage.

### B · Model preparation with execution details expanded

```text
Loading model weights                             ● Live · synced 2s ago
CUDA:0 · BF16       Runtime 01:42                 Next: Apply selection
✓ Hardware   ✓ Setup   ✓ Data   ◉ Model   ○ Train   ○ Save
▾ Execution details
  ✓ Hardware allocated             03:23 queue
  ✓ Environment initialized        00:42
  ✓ Dataset loaded                 00:08
  ✓ Dataset split                  00:01
  ✓ Tokenization completed         00:12
  ✓ Tokenizer loaded               00:03
  ◉ Loading model weights          00:36 so far
  ○ Apply Spectrum selection       ○ Initialize trainer
  ○ Verify gradients and optimizer ○ Train
```

Order by actual events, not this example. Distinguish tokenizer and weights. Say “Model loaded” only after weight loading completes. Show trainable count and fraction from measured selection evidence, not the policy percentage. Hide inapplicable steps for full weights or other strategies.

### C · Optimization and validation

```text
Training · Optimizer step 6 / 10                  ● Live · synced 3s ago
[████████████░░░░░░░░] 60% of updates             Next validation: step 8
Train loss 0.3421   Validation 0.3812 @ 6   Learning rate 4.72e−6
Runtime 02:14       3.2 samples/s            ~00:32 training remaining
✓ Setup   ✓ Data   ✓ Model   ◉ Training   ○ Save
[Loss · train + validation]           [Resources · CPU RAM GPU VRAM]
▸ Execution details     ▸ Live logs (PR 03)     ▸ Recipe
```

While validation is active use “Validating at step 6” and retain the previous measured loss with its step until the new observation arrives. No interpolation. Use the effective schedule, not microbatches or the original draft. Only show remaining time if a credible training estimate is supplied; never infer whole-job ETA. Omit unknown totals, disabled validation and unsupported metrics.

### D · Publication and finalization

```text
Publishing checkpoint                                ● Live
✓ Training 10/10 · 100% of updates    ✓ Weight updates verified
✓ Model serialized                    ◉ Uploading private checkpoint
○ Verify uploaded checkpoint          ○ Finalize experiment
Next: reload checkpoint and verify results
```

Only show success and eligible checkpoint actions after coordinator verification. Retain the timeline, charts, recipe, cost estimate vs billed-cost distinction and existing checkpoint and evaluation actions.

### E · Disconnected, cancellation and failure variants

```text
Connection interrupted · Last successful synchronization 42s ago
Last confirmed: Training · step 6/10. Remote job may still be running.
[Reconnect] [Open HF job ↗]

Cancellation requested · Waiting for provider confirmation
Last confirmed: Loading model weights                     [Open HF job ↗]

Failed during checkpoint upload · Training finished 10/10
No verified checkpoint available. [Execution details] [Open HF job ↗]
```

## Proposed folder structure

```text
dashboard/src/features/
  compute/RemoteRun.tsx                 compose overview and existing actions
  compute/monitoring/
    overview.ts                         derive state, next milestone and timing
    RunOverview.tsx                     compact headline, health and metrics
    PhaseStrip.tsx                      accessible progress and disclosure
    overview.test.ts, RunOverview.test.tsx
  runs/RunTimeline.tsx, timeline.ts     reuse event labels and existing history
```

## Implementation checklist

- [ ] Derive a single display model from PR 01. Final run outcome takes precedence over pending cancellation, provider finalization and active phases. Overlay freshness independently. Label stale values “last confirmed”; do not advance progress locally.
- [ ] Handle nested validation, repeated phases, missing starts, disabled steps and sparse metrics. Show measured elapsed durations only; avoid summing nested intervals. Preserve probe, evaluation, local and historical views without artificial training stages.
- [ ] Mount above charts. Keep one set of actions. Reconnect only synchronizes. Leave the logs slot absent until [PR 03](03-expandable-logs.plan.md). Preserve expansion, focus and scroll through updates; reset on run switch.
- [ ] Use shared theme tokens, Geist Mono metrics, typed InfoHint, text plus icons, semantic progress and polite announcements on phase changes only. Stack charts and wrap phases on narrow screens. Respect reduced motion.
- [ ] Test A–E with synthetic history and fake time, run switching, late responses, provider completion before receipt, recovery and terminal failure. Verify no extra subscription or submit request.
- [ ] Manual: replay A–E in both themes and System at desktop and phone widths using keyboard only. Identify current operation and next step without opening details. Check validation at steps 6 and 8, final upload, recovery and existing timeline/chart controls.

## Verification and acceptance

- [x] Run `make check` and `make web` with offline fixtures. Record results and limitations here. No paid runs, retries or Hub writes.
- [ ] Complete the manual walkthrough above and request user acceptance separately. After acceptance, link this plan to the monitoring section of the Hugging Face Jobs how-to in [the handbook](../../handbook/README.md).

Offline evidence: `make check` (307 Python tests) and `make web` (58 dashboard tests and production build) passed. No live provider or interactive browser verification. Human acceptance: pending. Open questions: none blocking implementation.
