# 1.2.13 · PR 05 — Adapter checkpoints, merged export and Hugging Face Jobs

**Implemented · [#66](https://github.com/Ocean-code-1995/gradient-gym/pull/66) · manual acceptance pending** · [Roadmap](../README.md#checkpoint-1213--lora-and-interactive-adapter-configuration) · [Architecture](../../architecture.md#lora-adaptation) · Requires [PR 04](04-placement-and-budget.plan.md) · Next [PR 06](06-evaluation-and-comparison.plan.md)

## Problem and outcome

Before: SFT serialization and the Jobs worker expect one standalone model. Saving a PEFT wrapper alone would produce an adapter that the existing evaluator cannot treat as a full model. After: keep a reusable adapter tied to the pinned base and independently verify a merged candidate. Enable training only once local and remote paths can honor this contract.

```mermaid
flowchart LR
  T[Trained PEFT wrapper] --> A[Save adapter first]
  A --> L[Reload on clean pinned base]
  L --> M[Merge into export copy]
  M --> V[Reload standalone model and compare logits]
  V --> C[Candidate for existing evaluator]
  A --> D[Adapter with base reference]
  C --> R[Verified receipt]
  D --> R
```

### Proposed artifact layout

```text
<run>/
  training/parameters.json         actual trainable names and checks
  training/adapter.json            base, revision, config, digest, byte counts
  adapter/
    adapter_config.json
    adapter_model.safetensors
  <existing candidate directory>/  merged standalone model + tokenizer
Private Hub model repository @ pinned commit
  <root>                           merged model and tokenizer only at top level
  adapter/                         separate adapter files, never auto-loaded at root
```

Keep the existing candidate directory contract. Use one reviewed empty private destination and a single coherent publication with separate allowlists and checksums for each file set. Preserve existing flat candidate validation; do not allow arbitrary nested paths. The evaluator stages only verified root files. Never put adapter_config.json beside merged weights. No new repository per artifact. If the provider cannot honor this contract, block submission rather than silently omit the adapter.

### Review and monitoring wireframes · illustrative

```text
Review training · SFT · LoRA r16 · seed 42
Base Qwen/Qwen3-0.6B @ pinned revision     [Inspect 56 targets]
Q + V · α32 · dropout 0.05                 2,293,760 trainable
Output: reusable adapter + merged candidate   [Why both? ⓘ]
[Local GPU] [Hugging Face Jobs ✓]           [Refresh GPUs]
Private destination [Use existing ▾]       [Check access]
Timeout [30 min]    Cost [Review required]  [Review training cost]
After valid review only: [Back] [Submit training job · Paid]

Run Detail / Saving
✓ Adapter saved   ✓ Base + adapter reloaded   ◉ Merging export
○ Verify standalone model   ○ Upload   ○ Verify private revision
After success: [Download adapter] [Download merged model]
```

## Proposed folder structure

```text
src/gradient_gym/
  training/sft.py, training/lora_export.py   save before merge, compare outputs
  artifacts/                                 manifests and file-set verification
  models/checkpoints.py                      identify standalone vs adapter
  execution/worker.py, contracts.py           publication and receipt evidence
  execution/capabilities.py                  lift verified gates only
  pipeline/quotes.py, remote_results.py       approval binding and download
dashboard/src/features/
  training/steps/ReviewStep.tsx
  compute/RemoteRun.tsx, compute/monitoring/
tests/integration/                            worker, receipts, fake Jobs and Hub
```

## Implementation checklist

- [ ] Bind base, tokenizer, revisions, adapter digest, target names, counts, output types and destination to draft, review and worker. Invalidate stale approvals on edits. Recheck capabilities, credentials, GPU and empty private destination without broadening permissions.
- [ ] Save atomically, reload in eval mode on fixed nonprivate test inputs and compare logits before/after merge and reload with documented dtype-specific tolerances. Preserve original weights; release temporary models to avoid unnecessary peak memory. Report merge duration separately.
- [ ] Extend worker packaging, safe lifecycle labels, remote verification, experiment reader/writer and downloads. Validate adapter metadata and both file sets at the same immutable revision. No pickle, traversal, symlinks, missing, unexpected or mismatched files. Never mark a partial upload successful.
- [ ] Enable supported local/Jobs SFT paths only after end-to-end checks. Keep unsupported continuation, evaluation of adapter-only files, implicit publication, automatic retries and dispatch from draft save disabled.
- [ ] Test tiny offline save/reload, duplicate application, precision drift, tampered receipt, missing tokenizer, stale quote, interrupted upload, recovery and existing non-LoRA downloads. Include the tracked worker archive import check.
- [ ] Manual: use fake provider and synthetic weights. Review both outputs, change rank and verify approval expires. Simulate success then a corrupted adapter hash; the latter must prevent verified status and evaluation.

## Verification and handoff

- [x] Run `make check` and `make web` with offline fixtures. Record results and limitations here. No paid jobs, Hub writes or downloads for acceptance.
- [ ] Complete the manual scenario above and request explicit user acceptance. Only then add “Adapter checkpoints, merged export and Hugging Face Jobs” to the LoRA guide in the [handbook](../../handbook/README.md).

Offline evidence: tiny Qwen save, reload, merge and tampered private digest checks. Human acceptance pending. No live GPU run or Hub publication verified. Remaining checklist items are review criteria, not claims of manual verification.
