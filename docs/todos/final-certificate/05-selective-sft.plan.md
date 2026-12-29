# FC-05 · Selective SFT and matched controls

**Draft** · [Roadmap and shared checks](README.md) · [Architecture](../../architecture.md#final-certificate-proposed)

Training 25% of modules need not train 25% of parameters. Match actual trainable counts before comparing a ranked selection with random controls.

```mermaid
flowchart LR
    A["Same base and traces"] --> B["Spectrum ranking"]
    B --> C["Selected parameter budget"]
    C --> D["Seeded random matches"]
    B --> E["Same SFT trainer"]
    D --> E
```

## Contract and limits

Reuse the proposed [Checkpoint 1.2.5 workflow](../README.md#checkpoint-125--model-analysis-and-selective-training), not its Qwen3 inventory, scores or masks. [Spectrum](https://github.com/QuixiAI/spectrum) ranks matrices within each eligible family. Scan Qwen3.5 independently, preview cutoffs such as top 25% per family, then freeze a policy before comparing outcomes. Report the actual unique trainable fraction separately, including the embedding/head policy. No assumption of linear speedup. LoRA and DPO are out of scope.

## Implementation and acceptance

- [ ] Inventory hybrid layer types, language versus vision modules, tied tensors, embeddings and heads. Verify scorer support and document exclusions. Stop if ranking is unsupported; never silently use full training.
- [ ] Pin scorer revision, scores, tie breaks, eligible names and counts. Choose a budget tolerance before results. Save selected names and deduplicated parameter counts.
- [ ] Match several seeded random selections by family and actual trainable budget. Reject impossible matches. Separate selection seeds from training seeds.
- [ ] Apply masks before optimizer creation. Check frozen weights stay unchanged, selected weights update and the complete model reloads. Match FC-04 data, loss, steps and hardware. Account for selection time separately.
- [ ] Offline tests: tied weights, zero or nonfinite scores, deterministic ties, seed replay, unreachable budgets and frozen-gradient checks.
- [ ] Manual review: compare selection manifests on one fixture. Expect equal family budgets within tolerance, explicit exclusions and distinct selection provenance.

**Evidence:** Not run. Record commands, results, limitations and explicit acceptance separately. After acceptance: `docs/handbook/final-certificate/selective-sft.md`.
