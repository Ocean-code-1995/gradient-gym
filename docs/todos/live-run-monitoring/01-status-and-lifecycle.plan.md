# 1.2.12 · PR 01 — Provider status, worker milestones and sync health

**Awaiting manual acceptance** · [Roadmap](../README.md#checkpoint-1212--live-run-monitoring-and-execution-transparency) · [Architecture](../../architecture.md#live-run-monitoring) · First of three.

## Problem and outcome

Before: the provider says it is waiting for hardware, but Run Detail says “Waiting for device”. After: distinguish provider scheduling, worker startup and an interrupted connection, even before the first metric. Deliver the data contract here; [PR 02](02-live-run-overview.plan.md) owns layout and [PR 03](03-expandable-logs.plan.md) owns diagnostics.

## Evidence and flow

```mermaid
flowchart LR
  HF[HF status and timestamps] --> A[Jobs adapter]
  W[Worker phases] --> G[GG_EVENT snapshot and backfill]
  A --> S[Existing sync operation]
  G --> S
  S --> R[remote.json and ordered run events]
  R --> D[Run detail API]
  D --> H[Monitor hook and validated run]
```

Keep three independent facts: provider state, latest confirmed worker operation and observation health. The provider can be running without a device report, or completed while the coordinator is verifying results. A slow operation is not a failed connection.

| Evidence | Meaning and fallback |
| --- | --- |
| Submitted, no provider acknowledgment | Awaiting confirmation. Preserve submission uncertainty; never resubmit on reconnect. |
| SCHEDULING + recognized capacity message | Waiting for requested hardware. Allocation is automatic if capacity becomes available; no guaranteed start, queue rank or ETA. Otherwise say Scheduling. |
| RUNNING, no worker evidence | Waiting for worker report. Do not assert installation, CUDA placement or training. |
| Worker events | Show the latest confirmed phase. Pair starts and finishes by operation instance; retain repeated validation and innermost failure. |
| Cancel pending | Request outstanding until provider confirmation. A completion race uses the actual result. |
| COMPLETED | Provider finished; let existing receipt and artifact checks decide run success. |
| ERROR, CANCELED, DELETED | Distinguish causes, stop runtime clock and preserve last evidence. Unknown stages retain the adapter error and last known state. |

### Proposed contract and handoff wireframe (illustrative)

Add optional fields to the normalized status and persisted projection, not the provider payload. Map known messages to a reason code and safe fixed copy; discard arbitrary text. Use provider timestamps (UTC Unix seconds) when available. Keep existing observed time for provider inspection; distinguish a successful event refresh from the timestamp of the last event. No credentials, raw exceptions or log bodies in the contract.

```json
{"state":"SCHEDULING","reason":"hardware_pending","submitted_at":1800000000,"observed":1800000203}
```

```text
Provider  Scheduling · Waiting for requested hardware     Queue 03:23
Worker    No report yet                                  Runtime —
Sync      Provider updated 3s ago · Worker events pending
                     ↓ provider starts
Provider  Running      Queue 03:23 (final)               Runtime 00:04
Worker    Waiting for first worker report
Sync      Provider current · Worker event refresh interrupted [Reconnect]
```

Queue = start minus provider submission, or observed minus submission while scheduling. Freeze on start or terminal observation using actual timestamps where available; omit incomplete or inverted intervals. Keep elapsed_seconds based on provider runtime, separate from queue and cost. Do not substitute local draft creation time. Persist state changes without appending a timeline event every poll.

## Proposed folder structure

```text
src/gradient_gym/
  execution/providers/huggingface/jobs.py  normalize status at the SDK boundary
  execution/launch.py, worker.py           bootstrap markers and device report
  training/sft.py                          selection milestones around freeze
  pipeline/remote.py, remote_results.py    sync, backfill and final verification
  artifacts/events/lifecycle.py            reuse phase timing
  api/jobs.py                              existing sync route
dashboard/src/features/
  jobsTransport.ts                         validate additive fields
  compute/useMonitor.ts                    freshness, retry and cache lifetime
tests/integration/{fake_jobs,test_jobs,test_hf_worker}.py
dashboard/src/features/compute/useMonitor.test.tsx
```

## Implementation checklist

- [ ] Extend the existing Status definition, adapter, projection and transport together. Allow legacy records with missing fields. Keep SDK calls outside React and the pipeline.
- [ ] Instrument actual bootstrap boundaries with bounded, fixed markers if available before the event writer exists. Keep launch standard-library only. Never assign synthetic worker IDs that collide with replay. When unsupported use “Waiting for worker report”.
- [ ] Reuse device probe, dataset_loading, dataset_split, tokenization, tokenizer_loading, weight_loading, trainer_initialization, gradient_preflight, optimizer_verification, optimization, validation_first_batch/completed, update_verification, serialization, checkpoint_upload and checkpoint_reload. Mark selection application separately from later verification. Do not infer a passed verification from a requested policy.
- [ ] Keep the existing five-second active-view sync. Track last successful provider and event reads separately; mark degraded on partial failure, interrupted on request failure, stale after three missed intervals. Retain previous values, refresh on return and stop after final reconciliation. No background service.
- [ ] Validate unknown JSON at the boundary. Deduplicate by run and event identity, not step. Test replay, gaps, out-of-order snapshots, recovery, unknown messages, missing timestamps, cancel races, terminal verification failure, legacy data and unchanged probe/evaluation parsing.
- [ ] Manual: replay the sample with a fake clock, then RUNNING without events, a device report, a broken event stream and recovery. Verify queue freezes at 03:23, runtime starts separately, sync recovers without duplicate events or another submission.

## Verification and acceptance

- [x] Run `make check` and `make web` with offline fixtures. Record results and limitations here. No paid runs, retries or Hub writes.
- [ ] Complete the manual walkthrough above and request user acceptance separately. After acceptance, link this plan to the monitoring section of the Hugging Face Jobs how-to in [the handbook](../../handbook/README.md).

Offline evidence: `make check` (307 Python tests) and `make web` (57 dashboard tests and production build) passed. No live provider or interactive browser verification. Human acceptance: pending. Open questions: none blocking implementation.
