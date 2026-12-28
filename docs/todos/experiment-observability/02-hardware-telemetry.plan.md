# Checkpoint 1.2.1 · Observability PR 02 — Hardware telemetry

**Awaiting acceptance** · Implementation approved · After [PR 01](01-run-timeline.plan.md) · Proposed branch: `feature/hardware-telemetry` → main.
[Roadmap](../README.md#checkpoint-121--experiment-observability) · [Architecture](../../architecture.md#experiment-observability-planned) · [Next: evaluation](03-evaluation-progress.plan.md)

## Is the GPU busy, and how much memory does this workload use?

Before: Gradient Gym shows the selected device and capacity; usage requires opening Hugging Face. After: a live panel above the loss or evaluation view becomes a replayable resource history after completion. A single sample cannot establish sustained utilization, minimum hardware or an out-of-memory diagnosis.

## Hardware Resources wireframe

Headline values are a measured L4 evaluation snapshot, in decimal GB. Curves below are illustrative, not historical samples.

```text
Hardware Resources ⓘ                                 ● Live · 5s refresh
NVIDIA L4 · Hugging Face Jobs                       [GPU 0 ▾] [Summary]

CPU             RAM                GPU             GPU VRAM
13%             60.0%              100%            93.4%
█░░░░░░░░░      ██████░░░░         ██████████      █████████░
                18.01 / 30 GB                      21.12 / 22.61 GB

Utilization (%)                                  [5m] [15m] [Full run]
100 ┤         ╭─────────────────────────────── GPU
    │        ╱  ╭───────────────────────────── VRAM
 75 ┤       ╱  ╱
    │      ╱  ╱  ╭──────────────────────────── RAM
 50 ┤     ╱  ╱  ╱
 25 ┤  ╭─╯  ╱  ╱  ╭──╮     ╭───╮
    │──╯───╯──╯───╯  ╰─────╯   ╰───────────── CPU
  0 └─────────────────────────────────────────
     00:00        01:00        02:00       03:00 elapsed
     [CPU] [RAM] [GPU] [GPU VRAM]                [Table] [Reset zoom]
```

Use ECharts, [semantic tokens](../dashboard-ui.plan.md#chart-conventions) and a panel-specific legend: blue CPU, amber RAM, mint GPU, lavender VRAM. Label series with units, patterns and toggle buttons. Tooltips show time, raw values and stage if known. Hide the selector for one GPU. Never combine utilization percentages across GPUs by summing. Provide keyboard equivalents, an accessible table, InfoHint, compact stacked layout, dark/light/system and reduced motion. On completion replace Live with Recorded, coverage and observed peaks.

## Collection and storage

```mermaid
flowchart LR
  HF[HF Jobs metrics] --> H[Hugging Face collector]
  L[Local · future] -.-> C[ResourceCollector contract]
  R[Runpod · future] -.-> C
  H --> C --> S[Validated ResourceSample]
  S --> M[One backend monitor per attempt]
  M --> W[ExperimentWriter] --> P[Resources Parquet + summary]
  P --> E[ExperimentReader]
  W --> B[Live sample buffer] --> E
  E --> A[Shared pipeline read] --> UI[CLI / API / React]
```

Use the installed [HF SDK fetch_job_metrics](https://huggingface.co/docs/huggingface_hub/en/package_reference/hf_api#huggingface_hub.HfApi.fetch_job_metrics) via `execution/providers/huggingface/`. Example inside the adapter, using the verified job reference and existing coordinator client:

```python
sample = next(api.fetch_job_metrics(namespace=namespace, job_id=job_id, follow=False), None)
```

- Sample roughly every five seconds while running, with bounded I/O, independent of browser refresh. A backend monitor or CLI watcher must be alive. Extend current on-demand monitoring so closing a tab does not stop collection while the owning process continues. Coordinate CLI, tabs and restarts with one leased sampler per root/run/attempt. No daemon requirement for reading results.
- The endpoint serves current metrics, not history. Timestamp receipt in UTC, distinguish provider time if available, record cadence and gaps. On reconnect continue from now. Timeouts, missing permission, unsupported hardware or malformed samples must never block cancellation, terminal reconciliation or receipt processing. Show stale, unavailable and partial separately. Stop on release; discard late samples.
- Normalize CPU percentage, RAM used/total bytes and per-GPU utilization and VRAM used/total bytes. Key by run, attempt, replica, sequence and device. Keep host data once per sample, not multiplied by GPU count. Reject nonfinite values, preserve zero, avoid division by zero. Persist only allowed fields; no SDK objects or credentials.
- Stage append-only samples under the existing live area, outside lifecycle SSE and event counts. Flush atomically before sealing, including failed and canceled runs when possible. Register optional files in the manifest. Read old runs as unavailable. Do not reopen sealed artifacts or mutate training fingerprints. Telemetry failure reports incomplete coverage, not a failed model. Verify integrity of files that are listed.
- Serve bounded time windows through the shared read path; use TanStack Query keyed by output root, run, attempt and range. Poll the local store, not HF per tab. Dispose timers and charts on switches. Never interpolate across gaps.

```text
runs/mbpp-full-sft/runs/2026-12-28/081848_training_<id>/
├── environment/
├── training/
│   ├── metrics.parquet
│   └── performance.json
├── telemetry/                  proposed; also on evaluation runs
│   ├── resources.parquet
│   └── summary.json
├── checkpoints/
└── logs/events.jsonl
```

## Summaries and research use

Report sample count, coverage, gap duration, average GPU and CPU utilization, observed peak and mean GPU VRAM, peak RAM and observed idle time. Weight means by covered seconds; bound each sample's support to one cadence or the next sample, whichever comes first, clipped to stage and job end. Exclude uncovered time. Idle means measured 0% GPU, not missing. Separate setup, training, validation and upload where timed boundaries exist; leave unknown periods unattributed.

Join elapsed time, compute cost estimate, samples/s and tokens/s only when measured counts and compatible durations exist. Never present estimated charges as invoices, provider VRAM as PyTorch tensor allocation, or a sampled peak as a guaranteed memory requirement. Inference servers may reserve memory.

**Synthetic future study**, same hardware at $2.50/h, same tasks and scoring. Compare quality per unit of compute, not utilization alone.

| Metric | Full SFT | LoRA | Spectrum |
|---|---:|---:|---:|
| Trainable parameters | 100% | 1.2% | 25% |
| Peak VRAM | 38 GB | 12 GB | 22 GB |
| GPU utilization | 94% | 78% | 89% |
| Training time | 42 min | 24 min | 29 min |
| Estimated compute | $1.75 | $1.00 | $1.21 |
| Accuracy | 48.2% | 46.9% | 49.1% |

Local and Runpod collectors, training methods, cross-run benchmarking and hardware recommendations are outside this PR.

## Implementation and acceptance checklist

Offline verification: `make check` and `make web` passed. Capture optional HF metrics with a per-run lease and replay resource history, observed peaks and gaps independently of the training journal. Browser walkthrough and human acceptance remain open; no new paid validation.

- [x] Define units and validated sample schema; implement HF adapter behind a small replaceable collector contract. Verify SDK timeout behavior with fakes.
- [ ] Add single-owner scheduling, restart and shutdown to backend and CLI. Test two tabs plus CLI, slow provider, unavailable metrics and release during fetch.
- [ ] Persist and replay optional telemetry; test crash recovery, duplicate observations, multi-GPU, gaps, duration weighting, stage boundaries, missing denominators and manifest corruption.
- [x] Expose bounded history and summaries. Implement live/replay panel, range selection, stale state and accessible table without rescaling step-based loss curves.
- [x] Run `make check` and `make web` offline. Verify a failed sampler cannot change training status or initiate paid work.
- [ ] Manually replay a synthetic L4 snapshot, disconnect and resume. Expect 93.4% VRAM, a visible gap and identical saved summaries after restart. Close the tab with backend running; reopen to see collected points. Check mobile, keyboard and themes.
- [ ] Record results, gaps and acceptance separately. After user acceptance add the resource reference to `docs/handbook/experiment-observability.md`.

Open question: select the bounded live staging format after measuring replay and crash behavior against existing artifact constraints. No external monitoring service or paid validation required.
