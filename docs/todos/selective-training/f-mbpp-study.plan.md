# Checkpoint 1.2.5f · MBPP comparative experiments

**Offline implementation · manual acceptance pending.** [Roadmap and shared checks](../README.md#checkpoint-125--model-analysis-and-selective-training) · [Architecture](../../architecture.md#model-analysis-and-selective-training-proposed)

**Problem.** The [existing Quick recipe](../../../configs/experiments/mbpp-hf.yaml) establishes a full-SFT path, not evidence for selective training. First verify end-to-end integration. Only then decide whether replicated training is worth paying for.

```mermaid
flowchart TD
    A["Pinned original Qwen3-1.7B"] --> B["Full SFT"]
    A --> C["Spectrum SFT"]
    A --> D["Matched random SFT"]
    A --> E["Base evaluation"]
    B --> F["Same development task protocol"]
    C --> F
    D --> F
    E --> F
    F --> G["Paired quality and efficiency report"]
```

## Existing evidence and proposed design

Historical Quick run aa4ef5b0, not a target or a new measurement: 1,720,574,976 trainable parameters, zero frozen, BF16 on A100 80 GB, 10 updates, 54.58 s training, 11.45 s save, 2.966 samples/s and 16.04 GiB peak recorded. Final logged training/validation loss 0.3355/0.3718 differs from the run-average training loss. Inspect the saved receipt before reuse.

```text
Review experiment set · Quick diagnostic only
A   Base             Qwen3-1.7B   no optimizer    [Verify baseline]
B   Full SFT         100%         aa4ef5b0        [Check compatibility]
C   Spectrum SFT     top 25%*     proposed        [Review selection]
D   Random SFT       match C      proposed        [Review seed]
* Example, decide after analysis; 38.6% with tied embedding in plan B.
Scan …   Training …   Evaluation …   Storage …   [Review individual quotes]
```

Use one independent random selection for Quick. A research comparison needs several, e.g. 42, 43, 44, and separate matched training seeds across methods. Predeclare counts using pilot variance, budget and desired precision. Do not confound selection variation with optimization variation. Report actual overlap and per-seed effects. No DPO, LoRA, new provider or Unit 7 run here.

## PR 08 · Reproducible recipes, feasibility and report

Historical evaluation `724aa14a` contains a course summary and protocol but no `attempts.parquet`. Keep its official base-versus-SFT result and the training measurements as historical evidence. They cannot establish a new paired contrast with Spectrum or random. Missing observations alone are not a reason to retrain.

**Before any paid study:** demonstrate a compatible development scorer that retains verified task rows for all arms. Current Hugging Face evaluation accepts only the Fundamentals protocol. If local scoring cannot run, stop and scope remote development evaluation separately. If the saved full checkpoint and training conditions qualify, reevaluate those weights on the same development tasks as the new candidates. Otherwise request a matched rerun or exclude the reference. Do not reconstruct rows or substitute the frozen course benchmark.

- [ ] Deliver reproducible recipes, an offline fixture report and a go/no-go record including missing evidence and separately priced actions. PR completion is not approval to spend. Keep live evidence pending until measured; never present fixture data as study results.

- [ ] Keep hand-edited masks separate from the primary Spectrum contrast. For an optional range, family or assisted study, record the hypothesis and final mask before scoring, generate controls from its actual budget and report any post-hoc edits as exploratory. Never add paid runs automatically.

- [ ] Verify exact base revision (historical prefix 70d244cc86cc), tokenizer, course traces, prompts, grouped split, data order, collated labels, effective schedule, code, dependencies and hardware. Historical Quick used 16 training tasks, 56 traces, eight validation tasks, seed 42, assistant-only NLL, AdamW, learning rate 1e-5, microbatch 1 and accumulation 16. Use resolved receipts, not YAML defaults.
- [ ] Freeze the chosen percentage, families, embedding policy, random matching, held-out development IDs, metric, interval and decision rule before observing comparisons. Use identical training settings within each seed. Never initialize selective runs from the full checkpoint.
- [ ] Verify row retention and paired replay using PR 06 before requesting paid work. Pin the development protocol and obtain fresh baseline inference if its fingerprint changed. Keep the 257-task benchmark out of tuning.
- [ ] Offline tests: synthetic experiment set with mismatched revision, split, cost basis, missing observation and changed seed. Verify eligibility decisions, reproducible masks, resource totals and zero provider calls during review.
- [ ] Obtain separate approval for each paid scan, training and evaluation. Verify unique private destinations, quotes, timeouts and stop criteria. No automatic retries. Record observed versus estimated costs.
- [ ] Quick review: inspect [comparison](e-experiment-comparison.plan.md) for loss, actual counts, frozen-weight checks, throughput, peak memory, training and total times. Report one-time scan, recurring selection and upload overhead separately. Do not extrapolate linear speedups.
- [ ] Research decision: compare ranked vs random for selection benefit, ranked vs full for quality and efficiency, and trained vs base for learning. Pair by task; report 95% intervals, regressions and seed variability separately. Predeclare a non-inferiority margin for preserved-quality claims and handle multiple comparisons. A Quick run cannot settle these questions.
- [ ] Manual: review a saved report with provenance and negative findings. Record whether to replicate, stop or revise. Hand off the mechanism, not Qwen3 scores or masks, to [FC-05](../final-certificate/05-selective-sft.plan.md).

**Evidence:** [Offline review and limitations](quick-review.md). Checklists remain acceptance criteria, not claims of live verification. After acceptance: `docs/handbook/f-mbpp-study.md`.
