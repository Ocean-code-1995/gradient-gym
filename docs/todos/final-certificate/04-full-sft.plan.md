# FC-04 · Full supervised fine-tuning

**Draft** · [Roadmap and shared checks](README.md) · [Architecture](../../architecture.md#final-certificate-proposed)

Convert a validated tool conversation into assistant-only labels. For example, supervise the Python call and final submission, not the environment’s returned table.

```mermaid
flowchart LR
    A["Validated traces"] --> B["Inspect actual labels"]
    B --> C["Full SFT"]
    C --> D["Private reload"]
    D --> E["Development evaluation"]
```

## Contract and limits

Reuse SupervisedFineTuning, native TRL NLL and the existing GPU preflight. No adapter, selection or RL here. Decide precision, sequence length, optimizer, schedule and memory budget from a smoke test; freeze them before FC-05. Validation loss on separate demonstrations is not agent reward.

## Implementation and acceptance

- [ ] Support the required architecture without changing the official inference template. Verify every final collated target against the pinned tokenizer and trainer; block truncated tool pairs, all-masked examples and unintended labels.
- [ ] Freeze training and validation manifests. If no independent validation traces exist, explicitly disable validation loss and retain task-level development scoring.
- [ ] Report actual device, dtype, trainable counts, live training and available validation loss, throughput, peak VRAM, elapsed time and cost. Require GPU; no silent CPU fallback.
- [ ] Run an approved smoke test before a separate full run. Save complete private Safetensors weights and reload in a fresh process. Evaluate the reloaded model beside the base via FC-02.
- [ ] Offline tests: tiny fixture optimizer update, padding and tool masks, unsupported template, disabled validation, reload parity and MBPP regression.
- [ ] Manual review: check a masked trace and loss replay. For the approved reference run, verify the persisted revision is the one evaluated and the comparison uses identical development IDs.

**Evidence:** Not run. Record commands, results, limitations and explicit acceptance separately. After acceptance: `docs/handbook/final-certificate/full-sft.md`.
