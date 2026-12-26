# Certificate 1 · Training Agents Fundamentals

**Goal** — Fine-tune [Qwen3-1.7B](https://huggingface.co/Qwen/Qwen3-1.7B) to solve Python problems with a live execution tool. Establish a full SFT baseline, then measure what changes with LoRA and Spectrum. This is a planning card. Results below marked “course” belong to Hugging Face.

[Course overview](https://huggingface.co/learn/training-agents-course/en/unit0/introduction) · [Fundamentals rules](https://huggingface.co/learn/training-agents-course/unit4/certificate) · [Submission Space](https://training-agents-course-fundamentals-certificate.hf.space) · [Implementation roadmap](todos/README.md)

## Training data and provenance

Use the published [MBPP teacher traces](https://huggingface.co/datasets/training-agents-course/mbpp-teacher-traces) (`train` split, CC BY 4.0). Keep the dataset credit, exact Hub revision and a record of transformations in the model card. This exercise uses the course's MBPP traces, distinct from the earlier Pi Mono livestream material.

1. The course sampled four trajectories per MBPP training problem across 464 problems. [Qwen3-32B](https://huggingface.co/Qwen/Qwen3-32B) received the task, rules, one example test and access to `run_python` in a persistent Python session.
2. The teacher wrote code, inspected execution results and could retry. The course kept attempts passing every test. Of 1,856 attempts, 1,380 succeeded across 385 distinct problems, averaging 1.2 calls per retained trace. The remaining 79 problems have no successful demonstration in this release.
3. The course checked for leaked credentials before publishing. Load the supplied traces directly to reproduce this path. Regenerating teacher outputs is a separate experiment.

```python
from datasets import load_dataset

traces = load_dataset("training-agents-course/mbpp-teacher-traces", split="train")
```

Record and pin the resolved revision for reproducible runs. Validate `task_id`, ordered `messages` and `tools`. Parse tool arguments as objects, verify tool names and call/result order, and report duplicate or malformed traces. Multiple valid solutions for one task are expected. Preserve distinct solutions and log any exclusions. The success filter underrepresents unsuccessful attempts, so inspect error recovery separately.

Sources · [Learning from Unit 2](https://huggingface.co/learn/training-agents-course/en/unit2/introduction) · [Understanding trace datasets](https://huggingface.co/learn/training-agents-course/en/unit2/trace-datasets) · [Generation and SFT exercise](https://huggingface.co/learn/training-agents-course/unit2/hands-on)

## Partition policy

Set fractions in the [checkpoint recipe](todos/certificate-1-checkpoint-1.plan.md#proposed-recipe). The default below reserves validation tasks while keeping the course benchmark external.

```yaml
data:
  split:
    strategy: grouped
    group_by: task_id
    train: 0.90
    validation: 0.10
    test: 0.00
    seed: 42
```

For all-data training set `train: 1.0`, `validation: 0.0` and `test: 0.0`. Omit validation scheduling and early stopping. Both profiles use [native TRL NLL](loss-functions.md#selecting-a-loss) with assistant-only targets.

Start with the [Checkpoint 1 plan](todos/certificate-1-checkpoint-1.plan.md). The grouped 90/10 development run can also be the submission candidate. The published rules do not require fitting every trace. The all-data profile is for reproducing the course recipe.

| Profile | Fit weights | Select settings | Evaluate |
|---|---|---|---|
| Course reproduction | All 1,380 published traces | Fixed course recipe, no validation curve | Course benchmark of 257 problems |
| Gradient Gym development | About 90% of training task IDs | Remaining 10% of training task IDs | Same benchmark after choices are frozen |
| Private data without an external benchmark | Example 80% | Example 10% | Reserve the last 10% before tuning |
| Private data with an independent benchmark | Training portion | Validation portion | Existing benchmark |

For the development profile, sort unique task IDs, shuffle with a recorded seed and reserve 39 IDs for validation. Keep 346 for training. Map each group back to all its traces. Persist the assignments and actual row counts. Verify disjoint IDs and check for duplicate task content across splits. A 90/10 task ratio does not imply 90/10 rows. For private datasets, group by the true dependency, such as source file or customer, or use a temporal cutoff for forecasting.

Use validation for model selection and [exploratory base-versus-SFT comparisons](todos/certificate-1-checkpoint-1.plan.md#evaluation-contract). Optionally refit on all training tasks with frozen settings before benchmarking. Record that refit as a separate run. Never use course evaluation problems for validation loss or early stopping. The certificate service also has its own hidden problems. Keep public benchmark results and hidden scores separate.

## Full SFT baseline

Follow [Unit 2 hands-on](https://huggingface.co/learn/training-agents-course/unit2/hands-on). Update all weights for two epochs with assistant-only loss, thinking disabled, learning rate `1e-5`, cosine decay, 5% warmup, effective batch size 16 and maximum sequence length 4,096. Record the exact model, tokenizer, training template, dependencies, seed, hardware and config. The development variant adds validation at a documented cadence.

[Trackio is optional](https://huggingface.co/learn/training-agents-course/en/unit0/onboarding). Omit `--trackio-space-id` to skip the course integration. Save logs and the official evaluation output independently. The planned dashboard should show validation points only when measured.

## Inspect the training targets

Proposed CLI (pending implementation):

```bash
gradient-gym inspect-data configs/experiments/mbpp-sft.yaml --sample 10
```

Use the same preprocessing, chat template, truncation and collation as training. Display the actual batch labels beside decoded tokens. In the standard causal language modeling setup, a label of `-100` tells the loss function to ignore that target. The model can still attend to earlier unpadded context. The trainer handles the next-token shift.

```text
Illustrative rendered spans                                      Target
Tool schema and user request to define double(x)                  context
Assistant header and template-supplied empty thinking block      context
Assistant calls run_python with def double(x): return 2*x       learn
Assistant end-of-turn token                                      learn
Tool reports that the test passed                                context
Assistant header and empty thinking block                        context
Assistant says “double is defined and the example passed.”       learn
Assistant end-of-turn token                                      learn
Padding                                                          ignore
```

Inspect generated tool-call syntax as well as Python code. The assistant must learn when to stop and wait for the tool. The tool result is supplied by the environment. Use template generation spans and final labels, since Qwen3 can render tool responses inside user turns. Role names alone cannot establish token boundaries.

The [official masking walkthrough](https://huggingface.co/learn/training-agents-course/en/unit2/completion-only-loss) shows 96 supervised tokens out of 438 on one trace. The dataset-wide fraction is about 34%. These are diagnostics, not pass thresholds. Inspect samples visually and scan the entire dataset for empty targets, supervised tool outputs, missing end markers and truncated calls. Report token counts before and after truncation. Fail preparation on invalid masks and report affected task IDs.

## Evaluation and submission

- Run the [Unit 1 evaluation protocol](https://huggingface.co/learn/training-agents-course/en/unit1/evaluating-agents) on the course's 257 problems, base first and candidate second in the same job. Use the base tokenizer, identical harness and three attempts per problem. Preserve the official `[compare]` line. Keep model-generated code in an isolated evaluation environment without credentials.
- Average the three [fractions of tests passed](https://github.com/huggingface/training-agents-course/blob/main/scripts/unit1/evaluate.py) per problem, not binary solve flags. Bootstrap the paired differences over 257 problem IDs with 5,000 draws for the course comparison. The 771 attempts per model are grouped by problem. Record the 95% interval and improved/regressed/tied counts. See [Gradient Gym statistics](statistical-evaluation.md).
- Follow the [Unit 4 certificate instructions](https://huggingface.co/learn/training-agents-course/unit4/certificate). SFT alone is eligible. Submit your own public Hub model ID and the comparison line showing at least +0.03 gain. The detailed rules accept full safetensors weights or a LoRA adapter on the required base. Keep the submitted commit public and unchanged through evaluation.
- The service independently evaluates hidden MBPP problems. Passing requires gain ≥ 0.03 with a 95% interval strictly above zero. A positive lower endpoint need not exceed 0.03. Recheck the linked rules before submission.

### Published course reference

[Official Unit 2 evaluation](https://huggingface.co/learn/training-agents-course/en/unit2/evaluate) reports one job with 48.0% base success, 71.9% after SFT, +23.9 percentage points (95% interval +19.4 to +28.3), and 139 improved, 23 regressed and 95 tied problems. A separate GSM8K check fell from 83.8% to 79.6%. Track both coding gains and regressions outside the training domain.

## Experiment record

Copy this section into each run report and use the completed fields for the model card. Leave unmeasured values blank.

| Field | Run evidence |
|---|---|
| Run ID, date, code commit, configuration and seed | |
| Base, tokenizer, dataset and template revisions | |
| Acquisition, license, filters, split manifest and task/trace counts | |
| Method, selected modules, trainable and total parameters | |
| Hardware, precision, effective batch, steps and training tokens | |
| Selection time, training time, validation time, total job time | |
| Tokens/s, peak GPU memory, GPU hours and billed cost | |
| Base and candidate success, paired gain and 95% interval | |
| Improved/regressed/tied tasks, tool errors, recovery and GSM8K | |
| Official comparison line, logs, model revision and certificate result | |

Compare full SFT, LoRA and Spectrum on identical splits, base revision, hardware, precision, token budget and evaluation settings. Record method-specific tuning and repeat across seeds when feasible. Time Spectrum scoring separately and include it in end-to-end cost. Fewer trainable weights may reduce optimizer memory without reducing wall time. Compare time to a fixed validation target as well as quality at a fixed budget. Include a matched random module selection control to isolate the benefit of SNR ranking.

[LoRA paper](https://arxiv.org/abs/2106.09685) · [Spectrum paper](https://arxiv.org/abs/2406.06623) · [Spectrum implementation](https://github.com/QuixiAI/spectrum) · [Dashboard plan](todos/dashboard-ui.plan.md)
