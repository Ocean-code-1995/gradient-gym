# Checkpoint 1.2.1 · Observability PR 01 — Run Timeline

**Awaiting acceptance** · Implementation approved · First of three · Proposed branch: `feature/run-timeline` → main.
[Roadmap](../README.md#checkpoint-121--experiment-observability) · [Architecture](../../architecture.md#experiment-observability-planned) · [Next: resources](02-hardware-telemetry.plan.md)

## What happened during this run?

Today [Results](../../../dashboard/src/features/Results.tsx) and [RemoteRun](../../../dashboard/src/features/compute/RemoteRun.tsx) print the same JSON array in two disclosures. A user waiting for a device cannot tell whether initialization is advancing. Replace both dumps with one searchable timeline. Keep private storage details separately, along with the existing checkpoint actions.

Before, an excerpt from Quick:

```json
{
  "id": 15, "stage": "training", "step": 8, "total": 10,
  "loss": 0.38755232095718384, "learning_rate": 0.0000025,
  "grad_norm": 12.5, "epoch": 2.0
}
```

After: **Step 8/10 · loss 0.3876 · validation 0.3727**. Event 16 supplies validation, not event 15. Expanding the row reveals both original records and full precision. Never deduplicate by step.

## Existing evidence and target UI

The recorded Quick SFT run contained **21 events**: 1 queued, 2 device probe, 3 placement and precision, 4 native label parity and longest-batch verification, 5–19 ten training and five validation measurements, 20 throughput, 21 success with a checkpoint reference. It does not establish when every initialization phase began. Replay existing evidence without manufacturing missing milestones.

```text
Run Timeline ⓘ                                               21 events
[Timeline] [Metrics] [Raw JSON]                            [Search…]
[All] [Setup] [Training] [Validation] [Artifacts] [Warnings] [Errors]

09:18:48  ● Deployment queued · Hugging Face Jobs
          ● Hardware initialized · NVIDIA A100 80 GB · BF16
          ● Training environment ready · cuda:0 · torch.bfloat16
          ● Data verified · native TRL labels and longest batch
          ▾ Training                                      10/10 updates
            Step    Loss    Validation    LR         Epoch    Details
              1     1.0567       —        0.00e+0     0.29       ›
              2     0.9543     0.6482     1.00e-5     0.57       ›
              3     0.7349       —        9.70e-6     0.86       ›
              4     0.4391     0.4195     8.83e-6     1.00       ›
              …                      [Show all]
              8     0.3876     0.3727     2.50e-6     2.00       ›
             10     0.3355     0.3718     3.02e-7     2.57       ›
          ● Training completed · 2.97 samples/s
          ● Private checkpoint saved · [Verified checkpoint ↗]
```

Measured values; illustrative grouping and local clock. Show timezone, elapsed time and durations only where recorded. Timeline defaults to milestones with repetitive updates folded. Metrics shows sortable numeric rows including gradient norm and epoch. Raw JSON offers searchable, formatted, redacted records. Keep failures visible even when details are collapsed. Example: “Model loading failed · no checkpoint saved” only when both facts are known.

## Target lifecycle and boundaries

```mermaid
flowchart TD
  D["Deployment: submitted → allocated → worker started → environment ready"]
  I["Initialization: GPU verified → dataset loaded and split → tokenizer and weights loaded"]
  V["Tokenization complete → assistant masks checked → trainer initialized"]
  T["Training started → optimizer updates → training complete"]
  E["Validation started → validation complete"]
  A["Serialization → upload started → upload finished → checkpoint verified"]
  C["Worker finished → GPU released → artifacts verified"]
  D --> I --> V --> T
  T --> E --> T
  T --> A --> C
```

This is a coverage map, not a forced sequence. Emit at actual boundaries; skip inapplicable work. Distinguish observed provider state from worker actions. Do not infer allocation from submission, verification from upload, or success from GPU release. Failed and canceled paths retain the last confirmed stage.

- Producers own facts; keep bootstrap standard-library-only. Use stable event kinds, category, severity, stage, timestamp, optional duration and allowlisted metadata. Preserve existing run, attempt, worker sequence and local cursor semantics. Add optional fields to v1 only if all validators support them; never rewrite sealed runs.
- Pipeline reconciles provider transitions once, separately from worker sequence numbers. Keep final completion authoritative and last. Do not emit post-seal verification events into an immutable record; show verification from its read result.
- Reuse the [event journal](../../../src/gradient_gym/artifacts/events/), replay and SSE. A pure selector under `dashboard/src/features/runs/` groups by attempt, stage and step for display only. Preserve training-only, validation-only, zero and missing values. Unknown kinds get a safe generic row; unsupported versions show a diagnostic.
- Apply the [UI conventions](../dashboard-ui.plan.md#design-system): Geist Mono numbers, keyboard tabs and disclosures, focus restoration, typed InfoHint, theme tokens, reduced motion and narrow layouts. Preserve scroll on updates. Never render arbitrary log HTML.

## Implementation and acceptance checklist

Offline verification: `make check` and `make web` passed. Record observed setup, training and checkpoint phases. Group sparse metrics for display while preserving the replay cursor and raw rows. Browser walkthrough and human acceptance remain open; no new paid validation.

- [x] Inventory local/remote producers, redaction, receipt validation and SSE; create synthetic fixtures matching the 21-event shape and failure paths.
- [x] Add lifecycle observations and paired timings without changing training, approval or checkpoint semantics. Test worker sequence replay across provider transitions.
- [x] Validate wire data with Zod; reconcile cursor gaps, duplicates, late events and run switches outside React views. Share a single timeline across local and remote detail.
- [x] Implement filters, grouped rows, metric table and safe JSON expansion. Remove duplicate event output, retain bucket details, cancellation and checkpoint actions.
- [ ] Run `make check` and `make web`. Cover long histories, same-step pairs, retry at step 1, interrupted initialization, missing timestamps, zero values, invalid versions, secrets and malicious text.
- [ ] Manually replay the Quick-shaped fixture: count 21 originals, ten steps, five validations, step 8 opens two events. Switch runs during replay; no stale entries or focus jumps. Check keyboard, light/dark/system and mobile.
- [ ] Record evidence, limitations and user acceptance separately. After acceptance publish the timeline section of `docs/handbook/experiment-observability.md`.

Open question for implementation review: which allocation and setup boundaries are observable before worker startup? Leave unavailable details absent. Hardware sampling belongs to PR 02; course progress to PR 03. No deployment or paid run required.
