---
name: ml-experimentation
description: "Design or review dataset preparation, reproducible training runs, ablations and statistical comparisons."
---

# ML Experimentation

Start from the [checkpoint](../../../docs/todos/certificate-1-checkpoint-1.plan.md) for MBPP or the actual experiment recipe. Record resolved configuration, code and dependency versions, pinned model, tokenizer and dataset revisions, fingerprints, transformations, split assignments and seeds. Record effective prompts via [prompt versioning](../prompt-versioning/SKILL.md).

Group MBPP by task ID before deriving examples. Verify disjointness and input-order invariance. Distinguish 90/10 development from 100/0 without validation scheduling. Keep the external benchmark out of tuning. Check final collated targets across the dataset, including truncation, padding and tool results; sample only for display. Reject incompatible objectives before expensive work.

Record actual placement, precision, trainable module names/counts, peak memory, throughput and elapsed time. Never silently fall back to CPU when a GPU is required. Distinguish smoke tests from results. Compare Spectrum against seeded random selections matched by module family and trainable budget. Report selection overhead separately.

Freeze the comparison and evaluation settings before opening test results. Pair by task, account for repeated attempts and separate training-seed variability from task uncertainty. Report effect sizes, intervals, limitations and regressions following the [evaluation design](../../../docs/statistical-evaluation.md). Never publish private examples or secrets in manifests.
