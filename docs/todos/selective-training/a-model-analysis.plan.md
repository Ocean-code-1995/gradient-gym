# Checkpoint 1.2.5a · Model analysis and persisted Spectrum scores

**Offline implementation · manual acceptance pending.** [Roadmap and shared checks](../README.md#checkpoint-125--model-analysis-and-selective-training) · [Architecture](../../architecture.md#model-analysis-and-selective-training-proposed)

**Problem.** Today a full-SFT recipe tells us nothing about the relative scores of its matrices. Scan one pinned model once, then let [the workspace](b-analysis-workspace.plan.md) explore 10%, 25% and 50% without loading weights again. No dataset, optimizer or training job is needed to calculate these scores.

## Reference and scope

Read [Spectrum §3.6–4.1](https://arxiv.org/pdf/2406.06623), the [repository](https://github.com/QuixiAI/spectrum) and its [implementation](https://github.com/QuixiAI/spectrum/blob/main/spectrum.py). Pin the actual commit before coding. The paper compares 25% and 50%; neither is an inferred optimum. The upstream CLI combines scanning and selection:

```bash
python spectrum.py --model-name Qwen/Qwen3-1.7B --top-percent 25
```

This is an upstream example, not a Gradient Gym command. Separate the Marchenko–Pastur threshold **inside a matrix** from the later percentage cutoff **across matrices**. High normalized signal-to-noise ratio (SNR) is a ranking heuristic, not evidence of MBPP relevance.

```mermaid
flowchart TD
    A["Pinned pretrained weights"] --> B["Inventory names, shapes, aliases and families"]
    B --> C{"Compatible verified scan?"}
    C -->|Yes| H["Read immutable analysis"]
    C -->|No and approved| D["Singular values per eligible weight matrix"]
    D --> E["Estimate noise scale and Marchenko-Pastur threshold"]
    E --> F["Normalized SNR and rank within family"]
    F --> G["Validate and seal artifact"]
    G --> H
    H --> I["Preview many independent selections"]
```

## Analysis contract

First support [Qwen3-1.7B](https://huggingface.co/Qwen/Qwen3-1.7B/blob/main/config.json). Discover actual modules and group by structural role, not substring matching. Inventory all unique parameters, including tied aliases. Score the seven projection families in plan B. Document excluded norms, biases and non-matrices. Handle embedding/head through an explicit fixed policy, not their own one-item ranking.

Follow the pinned implementation: singular values S, noise estimate IQR(S)/1.349, threshold σ × (1 + √(min dimension / max dimension)). Divide the sum above threshold by the noise sum and then by the largest singular value. Check empty-noise handling against upstream. Distinguish valid zero scores from zero denominators, NaN, failed decompositions and unsupported shapes. Never silently rank invalid rows. Break equal scores by canonical module name and flag cutoff ties.

Proposed private artifact, scoped to the selected output root:

```text
analyses/<analysis-id>/
  manifest.json       schema, input fingerprint, scorer, device, dtype, duration, checksums
  modules.parquet     name, family, block, shape, unique count, alias, eligibility,
                      raw normalized SNR, family rank, status, exclusion reason
```

Key by exact model revision or local weight digest, architecture/inventory, scorer version, numerical settings, precision and family scope. Exclude downstream selection percentage and dataset. Store no model tensors or credentials. An incomplete scan is diagnostic only. Include actual compute backend in the scan identity. Validate memory limits on a small parity fixture before a full scan.

## Execution boundary

Start with explicit local CPU analysis. Read the Safetensors index and headers, resolve tied aliases from the model configuration, then load one eligible matrix at a time. Budget for dtype conversion and decomposition workspace, not just stored weight bytes. Release buffers after recording each result. Do not instantiate a trainer or require the entire model on a GPU.

Offer local CUDA or Apple MPS only after a capability probe for the required operations and precision. Show the actual device and fail clearly if the requested path is unavailable; offer a separate CPU scan, never an implicit fallback. This does not relax GPU requirements for training. Remote scans are deferred.

## PR 01 · Inventory, scoring and persistence

- [ ] Test bounded reads on a sharded fixture, including missing aliases, memory refusal, cancellation and unsupported accelerators. Verify no eager model allocation.

- [ ] Define typed scan request, progress, errors and immutable result. Keep imports lazy and source weights read-only.
- [ ] Implement bounded matrix processing with explicit device, dtype and memory preflight. Fail on unavailable requested GPU; never silently download or rescan.
- [ ] Verify scores against a pinned non-interactive reference fixture. Record scorer commit, numerical tolerance and any intentional differences from the upstream exporter. Compare raw scores and family ordering on identical matrices, with ties tested separately. Save expected top-25/50 names for PR 03.
- [ ] Persist through artifact services; verify hashes before reuse. Provide shared Python, CLI and API operations for inspect, explicit scan and reopen. No new remote compute provider.
- [ ] Offline tests: rectangular, tied, degenerate and unsupported matrices, input-order invariance, stale revisions, corrupt or partial cache and cancellation.
- [ ] Manual: reopen a synthetic scan offline, vary the percentage three times and confirm one analysis ID, unchanged scores and no further weight reads or dispatch.

**Evidence:** [Offline review and limitations](quick-review.md). Checklists remain acceptance criteria, not claims of live verification. After acceptance: `docs/handbook/a-model-analysis.md`.
