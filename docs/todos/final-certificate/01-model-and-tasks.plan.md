# FC-01 · Model and task selection

**Draft** · [Roadmap and shared checks](README.md) · [Architecture](../../architecture.md#final-certificate-proposed)

Today the remote preset rejects Qwen3.5. A new, explicit final-certificate recipe should resolve a task manifest without weakening the MBPP checks or starting a job.

```mermaid
flowchart LR
    A["5,000 train tasks"] --> B["Filter overlap and files"]
    B --> C["Cap per source: 885 expected"]
    C --> D["Training sources"]
    C --> E["Development sources"]
```

## Contract and limits

Use [SmolDataEnvs v1.1](https://huggingface.co/datasets/FineEnvs/SmolDataEnvs/blob/v1.1/README.md) and [build_train_split](https://github.com/huggingface/training-agents-course/blob/main/scripts/unit5/train_grpo_data.py). The 61 verified eval rows belong to 144 eval tasks; 85 verified test rows belong to 250 test tasks. Reserve both families, including their answers. Only source identifiers may inform exclusion. Never use the optional harder test benchmark for selection.

Resolve Qwen/Qwen3.5-2B and Qwen3_5ForConditionalGeneration. Open question: which locked Transformers, TRL and vLLM versions support training and serving this architecture? Prove both paths before a large download or paid run.

## Implementation and acceptance

- [ ] Add explicit model, dataset and protocol combinations in config and quote validation. Pin resolved commits and file inventory; check data and redistribution rights.
- [ ] Reproduce upstream exclusions by Kaggle dataset and bucket prefix, CSV/TSV/JSON file checks (10 MiB limit), six tasks per source, difficulty rotation and seeded shuffle. Compare IDs with upstream; diagnose drift rather than forcing 885.
- [ ] Group linked sources and prefixes before assigning a seeded 90/10 split. Report actual counts by difficulty and reject leakage or empty partitions. Preserve task IDs through trace generation.
- [ ] Expose read-only inspection through pipeline, CLI and dashboard; show excluded counts, split fingerprint and reasons, never gold answers.
- [ ] Offline tests: shuffle inputs, alias sources, duplicate IDs, missing files, unsupported formats, overlap and incompatible MBPP presets.
- [ ] Manual review: inspect twice with one seed. Expect identical IDs and fingerprints, zero shared sources and no provider dispatch.

**Evidence:** Not run. Record commands, results, limitations and explicit acceptance separately. After acceptance: `docs/handbook/final-certificate/model-and-tasks.md`.
