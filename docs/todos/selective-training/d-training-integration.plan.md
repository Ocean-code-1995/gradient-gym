# Checkpoint 1.2.5d · Training integration and selection receipts

**Offline implementation · manual acceptance pending.** [Roadmap and shared checks](../README.md#checkpoint-125--model-analysis-and-selective-training) · [Architecture](../../architecture.md#model-analysis-and-selective-training-proposed)

**Problem.** A preview of 49 matrices is not evidence that the optimizer trained those tensors. Bind the reviewed [selection](c-selection-controls.plan.md) to local and Hugging Face SFT before any updates. Preserve today's full-only recipes and older records. Do not introduce another trainer or implement DPO.

```mermaid
flowchart TD
    A["Draft plus selection fingerprint"] --> B["Validate and quote"]
    B -->|Explicit approval| C["Worker verifies loaded base and mask"]
    C --> D["Apply freezing before optimizer"]
    D --> E["Verify optimizer groups and tied aliases"]
    E --> F["Existing SFT and live telemetry"]
    F --> G["Complete checkpoint and verified reload"]
    G --> H["Experiment reader and comparison"]
```

## Proposed run review and result

```text
New Experiment / SFT                       [Edit selection]
Qwen3-1.7B · 70d244…      Spectrum · top 25% per family
49/196 projections + tied embedding       663,486,464 (38.6%)
Scan scan-example   Selection selection-example   Training seed 42
[View resolved YAML]   [Inspect names]   [Review training cost]

Run detail / Parameter selection
Reviewed 663,486,464   Applied [worker count]  Optimizer [verified / blocked]
Scan time …  Selection time …  Training …  Save …  End-to-end …
Device …     Precision …       Peak allocated …   Cost basis …
[Selection receipt]  [Clone to draft]  [Compare experiments]
```

Counts above are architecture estimates until worker confirmation. Keep scan time and cost linked once per analysis; report cached reuse separately from per-run selection overhead. Never treat parameter bytes as peak device memory or runtime estimates as billed spend.

## Contract and limits

Pass a compact, checksummed selection bundle to the worker, not a coordinator-local path or the model weights. Resolve the model from the pinned **original base**, not a previously trained run. Check exact names, shapes, parameter identities, policy and hashes. Fail closed before an optimizer step on any mismatch, including unexpected model wrapping. No automatic fallbacks or paid retries. Freeze before optimizer construction; compare optimizer membership by parameter identity, not display names. Preserve full inference weights when saving.

Extend existing experiment manifests and training parameter/performance records, not a parallel writer. Include reviewed and applied selection IDs, observed counts, trainable names, selection seed, training seed, score reference, dtype, device, optimizer, loss, data fingerprint, throughput, peak memory metric definition, elapsed phases and checkpoint digest. Legacy records missing new fields show unavailable, not inferred zeros.

## PR 05 · Selection-aware verification and dashboard labels

The [current trainer](../../../src/gradient_gym/training/sft.py) checks only block 0's query matrix. A last-seven-block mask correctly freezes that matrix. Replace the fixed probe rather than weakening the update check. The [remote receipt](../../../src/gradient_gym/execution/contracts.py) must confirm the same evidence as the local path.

- [ ] Before trainer initialization, reconcile tied tensors, freeze the complement and estimate memory from all resident weights plus trainable gradients, optimizer state and working memory. Revisit the MPS full-AdamW guard without bypassing headroom checks.
- [ ] After the longest-batch backward pass, require finite gradients on participating selected tensors, no frozen gradients and at least one nonzero selected gradient. Verify optimizer membership before the first step. Record deterministic bounded probes from active and frozen tensors; skip frozen probes only when none exist.
- [ ] After optimization require a positive step count, finite selected values, evidence of an actual selected update and unchanged sampled frozen values. Persist probe identities, coverage, checks and observed counts. Do not claim every weight changed or full frozen coverage from sampling. Reject missing or inconsistent evidence for new selective receipts; preserve historical reads.
- [ ] Regression tests: freeze block 0 Q while training only late blocks with gradient checkpointing and frozen embeddings. Require success on a tiny fixture. Fail no-op, disconnected gradients, nonfinite updates, modified frozen probes and incorrect optimizer membership.
- [ ] Derive labels from resolved method, strategy, origin, actual share and overrides. Replace Full SFT assumptions in ExperimentSetup, Explorer, Results, Comparison, EvidencePanels and EvaluationProgress, including help text. Test full, Spectrum, Custom (+2/−1) and legacy unknown states across setup, progress and replay.

- [ ] Round-trip Full, Spectrum, range, family, random and custom drafts through local and remote preflight. Verify the final mask hash and provenance, including parent and overrides, not just the original cutoff. A stale saved mask must block dispatch. Confirm both additions update on a nonzero-gradient fixture and the excluded matrix stays frozen.

- [ ] Wire Use in Experiment into a new draft. Carry the approved analysis and selection identity through Python, CLI, API, quote and worker packaging. Invalidate approval when model, policy, mask or execution terms change.
- [ ] Extend preflight only for validated selection variants. Preserve existing model, dataset, optimizer, GPU and cost checks. Check remote payload limits before quoting.
- [ ] Apply masks before trainer optimizer initialization and verify actual groups. Export a complete private checkpoint and compare fresh-process reload on fixed inputs.
- [ ] Record reviewed vs observed values; separate scan, selection, optimization, save, upload and job wall time without double counting. Show missing telemetry and discrepancies.
- [ ] Offline tests: tiny tied model, expected optimizer membership, frozen tensors unchanged, at least one selected tensor updated, tampered bundle, stale quote, local/worker parity, old full receipts and reload.
- [ ] Manual: inspect a synthetic run, compare names with the preview, switch back to Full and verify no stale mask. Replay a conflicting receipt and confirm a blocking message. Real jobs belong to plan F.

**Evidence:** [Offline review and limitations](quick-review.md). Checklists remain acceptance criteria, not claims of live verification. After acceptance: `docs/handbook/d-training-integration.md`.
