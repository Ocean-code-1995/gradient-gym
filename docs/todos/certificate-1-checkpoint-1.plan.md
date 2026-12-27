# Certificate 1 · Checkpoint 1 — Base vs full SFT, live training and paired MBPP evaluation

[Certificate card](../certificate-1.md) · [Architecture](../architecture.md#loss-functions) · [Roadmap](README.md#phase-1--data-and-configuration)

[Implementation architecture sub-plan](certificate-1-checkpoint-1.architecture.md) — Module boundaries, coding conventions, testing and review sequence.

## First usable experiment

**Merged in #1 · Local Quick verified on Qwen3-0.6B. Reference-model development run and acceptance pending.** The problem is that inspecting a dataset cannot tell us whether fine-tuning helped. A user should be able to run the unchanged base, train from that same revision, watch both loss series, reload the saved candidate and inspect a paired comparison without leaving the dashboard. Terminal-only use remains supported.

**Exit criterion:** demonstrate the real development loop through the [minimum dashboard](dashboard-ui.plan.md#checkpoint-1-workspace) and CLI. A mock replay, a falling loss or a completed training job alone does not count. A negative or inconclusive result is a valid outcome. No certificate submission, publication or paid compute is implied.

| Profile | Inputs and purpose | Evidence |
|---|---|---|
| Offline smoke | Tiny synthetic traces, deterministic events and fractional scores. No Hub, GPU or generated-code execution. | Plumbing, error handling, chart replay and exact statistical fixtures only. |
| Quick real run | Pinned Qwen3-1.7B, 16 complete training task groups, 8 fixed validation IDs, one attempt per model per task. Cap at 10 optimizer steps, log each step, validate every 2 steps and at the end. | Verify real updates, reload, inference and live events. Descriptive only; no improvement claim. |
| Development (default for comparison) | Train on 346 task IDs. Score both models on the same 39 validation IDs, three attempts each. | Exploratory comparison for iteration. These tasks inform selection, not generalization claims. |
| Frozen course comparison | After recipe and candidate selection, evaluate base first and candidate second in one isolated job on 257 sanitized test IDs × 3 attempts each. | Separate opt-in benchmark, not a prerequisite for development acceptance. Never tune against it. |

For development, join the persisted validation IDs to pinned [original MBPP problems and tests](https://huggingface.co/datasets/google-research-datasets/mbpp) from the full train/validation source pool. Check one problem per ID, expected schema, prompt construction, no overlap with training or test, and valid test setup. Do not use teacher solutions as evaluation prompts. Draw quick subsets deterministically from the existing partitions and persist IDs; never resplit the subset. Disable development scoring on 100/0 unless an independent development set is supplied.

### One recipe, independently repeatable stages

The CLI and local dashboard share the pipeline. The reference recipe remains 1.7B. On the 24 GB Apple M4, full 1.7B exceeded MPS memory with both AdamW and Adafactor. The explicit [local Quick preset](../../configs/experiments/mbpp-local-quick.yaml) uses Qwen3-0.6B, Adafactor and one example per update. This is a hardware diagnostic, not a reproduction of the reference recipe. No automatic downsizing or CPU fallback.

Use `baseline` instead of `run` to stop after scoring the base. Use `resume --run <id>` on a prepared or baseline job to start SFT from the original base, reusing compatible scores. This does not resume optimizer state. Use `evaluate --run <id> --fresh` to refresh both scores. A development split with no validation tasks is training-only.

```bash
gradient-gym run configs/experiments/mbpp-local-quick.yaml --profile quick
gradient-gym run configs/experiments/mbpp-sft.yaml --profile quick
gradient-gym run configs/experiments/mbpp-sft.yaml --profile development
gradient-gym evaluate --run <run-id> --compare-base
gradient-gym report --evaluation <evaluation-id>
```

1. Resolve and review inputs, compute target, disk and isolation readiness before spending compute. Validate the split and actual supervised labels. Probe the longest intended batch before the expensive run. Stop with actionable advice if unsupported or out of memory; never silently change method, device, precision or sequence length.
2. Evaluate and persist the untouched base first for development. Reuse only a complete baseline with identical model revision, task set, prompt, tokenizer, harness, scorer, attempts, generation settings, seeds and execution environment. Show reuse and allow a fresh baseline. Never substitute an old score for the official same-job pair.
3. Release inference memory, reload the pristine pinned base for full SFT, record real optimizer steps and stream train and validation loss. Save final weights, tokenizer and manifest as a separate artifact. Use the final step by default; freeze any different selection rule in advance. No retention manager required.
4. Reload the candidate in a fresh inference process, check tool formatting against a fixture and evaluate it with the same protocol. Persist each attempt, including failures. Re-evaluation creates a new evaluation ID, not a new training run.
5. Rebuild the comparison from disk without loading weights. Preserve both IDs, resolved inputs, timing, peak memory where available and observed device. Report failed or interrupted stages separately; retry explicitly, never publish a partial comparison as final.

### Evaluation contract

Follow the [course scoring code](https://github.com/huggingface/training-agents-course/blob/main/scripts/unit1/evaluate.py), [paired procedure](https://huggingface.co/learn/training-agents-course/unit1/evaluating-agents) and [Unit 2 comparison](https://huggingface.co/learn/training-agents-course/unit2/evaluate). Pin the reviewed harness revision. Capture task-level records before aggregation; summary lines alone cannot support replay. Retain the original course comparison line for course runs.

- Each attempt scores tests passed / total tests, not just all-or-nothing success. Average attempts within task, then average tasks equally. For each ID subtract base from SFT. Report both means, the absolute gain in percentage points, improved/regressed/tied counts and drill-down examples.
- Resample whole paired task differences 5,000 times with replacement, seed 0, using the course ordering and percentile indices. Report the 95% interval conditional on these checkpoints. This profile overrides the generic 10,000-draw default. No McNemar test on fractions, no bootstrap share as a p-value, no training-seed claims.
- For the frozen pair, intervals strictly above/below zero support improvement/regression respectively; otherwise report inconclusive. Separate practical gain and certificate eligibility from statistical direction. Development results stay exploratory. Never substitute validation loss for task performance.
- Preserve scored model failures in the denominator. Missing records, worker failures, duplicate attempts, empty tests or mismatched protocols block final reporting. Run generated Python only inside a disposable isolated worker without credentials, network or writable host mounts, with time and resource limits. Stage inputs separately. If isolation is unavailable, block execution, not replay.

## First run

Use [Qwen3-1.7B](https://huggingface.co/Qwen/Qwen3-1.7B) with the [published teacher traces](https://huggingface.co/datasets/training-agents-course/mbpp-teacher-traces). Start with full SFT and a validation curve. Full fine-tuning describes the trainable weights. The split independently specifies which examples update them.

The [Fundamentals submission rules](https://huggingface.co/learn/training-agents-course/unit4/certificate) specify model origin, public weights, paired evaluation and hidden scoring. They specify no minimum fraction of training traces. Use the development checkpoint as a candidate if it meets the requirements. A second fit is optional.

| Profile | Allocation | Purpose |
|---|---|---|
| Default candidate | 346 training IDs, 39 validation IDs from 385 | Monitor overfitting and select a checkpoint |
| Strict [Unit 2 reproduction](https://huggingface.co/learn/training-agents-course/unit2/hands-on) | All 1,380 traces, no internal holdout | Match the published data budget and training recipe |
| Optional refit | All training IDs with settings fixed after development | Use all demonstrations and record a new run ID |

The 257 [course evaluation problems](https://huggingface.co/learn/training-agents-course/en/unit2/evaluate) stay outside preparation. Use them for a frozen comparison. Hugging Face scores separate hidden problems. Private projects lacking an external benchmark reserve their own test split before tuning.

## Proposed recipe

```yaml
experiment:
  name: mbpp-full-sft
  seed: 42
model:
  name: Qwen/Qwen3-1.7B
  enable_thinking: false
data:
  dataset: training-agents-course/mbpp-teacher-traces
  source_split: train
  split:
    strategy: grouped
    group_by: task_id
    train: 0.90
    validation: 0.10
    test: 0.00
    seed: 42
training:
  method: sft
  selection:
    strategy: full
  loss:
    provider: trl
    name: nll
    targets: assistant_only
  max_length: 4096
  epochs: 2
  learning_rate: 0.00001
  scheduler:
    type: cosine
    warmup_ratio: 0.05
  batch:
    per_device: 8
    gradient_accumulation_steps: 2
  eval_steps: 25
```

The [Unit 2 reference](https://huggingface.co/learn/training-agents-course/unit2/hands-on) uses one device. Derive effective batch as per-device batch × accumulation × data-parallel workers (16 here). A reviewed local override such as 1 × 16 can reduce memory pressure; record it as a variant, not identical reproduction. The quick profile overrides epochs and validation cadence with its explicit step limits. Pin dependencies, precision and checkpointing settings before claiming reproduction.

For the strict course profile replace `data.split` with the following block and remove `training.eval_steps`. Keep the external benchmark independent. Save the exact resolved revisions and template fingerprint for both profiles.

```yaml
data:
  split:
    strategy: grouped
    group_by: task_id
    train: 1.0
    validation: 0.0
    test: 0.0
    seed: 42
```

## Verification record · local Quick

[How to reproduce the local Quick workflow](../handbook/mbpp-sft.md). This guide covers the smaller diagnostic run only; full checkpoint acceptance remains open.

- Run `1eccd1a73bcf436692262a1c84be5ae2`: Qwen3-0.6B on Apple M4 MPS, BF16, full SFT with Adafactor. Validated 1,380 traces from 385 IDs; Quick selected 56 train and 32 validation traces. Verified native TRL labels, longest batch, 10 training points, 5 validation points, weight update and fresh-process reload. Training through save took 86.1 s.
- Base 29.17%, candidate 37.50%, +8.33 percentage points, paired 95% interval [0, 25]. One task improved, seven tied. Diagnostic only. The dashboard and offline CLI replay agreed.
- Evaluation `f69405277ec94d27840afb191ea1c721` reused the compatible baseline and reloaded saved weights without training; the comparison JSON matched exactly. These historical artifacts were local and not committed. New runs use the [dated record layout](experiment-artifacts.plan.md).
- Outstanding: reference-model Quick and full 39-task development comparison on higher-memory hardware, then user acceptance. Do not infer certificate readiness from the smaller run.

## Acceptance checklist

Grouped allocations and scheduling are covered by [split invariants](../../tests/unit/test_group_splits.py) and [recipe tests](../../tests/test_loop.py). Checked training items refer to the recorded local Quick run, not the 1.7B model or a current certificate result.

- [x] Validate all three ratios and reject nonfinite, negative or infeasible allocations. Verify 90/10/0 yields 346/39/0 task IDs and 100/0/0 yields 385/0/0 with no scheduled validation.
- [ ] Resolve `trl/nll` to native assistant-only SFT. Verify [compatibility errors](../loss-functions.md#validation-stages) for unknown providers, `trl/sigmoid` with SFT and missing custom loss inputs. Check stderr and nonzero exit status.

```bash
gradient-gym validate configs/experiments/mbpp-sft.yaml
gradient-gym prepare configs/experiments/mbpp-sft.yaml
gradient-gym inspect-data configs/experiments/mbpp-sft.yaml --sample 10
```

- [x] **Validate.** Check the [trace schema](https://huggingface.co/learn/training-agents-course/en/unit2/trace-datasets), tool definitions, structured arguments and call/result order. Report trace counts, unique task counts, duplicates and rejected rows with reasons. Flag unexpected differences from the pinned release.
- [x] **Split.** Sort unique task IDs, shuffle with the recorded split seed and round each positive validation and test group count up, assigning the remainder to training if at least one group remains. Assign every trace of an ID together. Verify disjoint IDs and check duplicate content across partitions. Save actual row counts and assignments in `split-manifest.json`. Reordering rows must leave assignments unchanged.
- [ ] **Prepare.** Use the same training template, tokenizer, truncation and collator as the trainer. Validate every prepared example. Save lengths, supervised token counts, truncation rates and rejection reasons in `dataset-report.json`.
- [ ] **Inspect.** Render a reproducible sample of final batch labels beside decoded text. Show the source task, partition, token IDs, supervised fraction and warnings. Sampling limits the display only. Verify that the report reproduces the [certificate card walkthrough](../certificate-1.md#inspect-the-training-targets).
- [ ] **Test.** Use small offline fixtures with repeated task IDs, missing tool responses and a truncated assistant turn. Fail on empty supervision, leaked tool-result targets or a missing expected end marker. Verify padding is ignored. Check the all-data profile cannot request held-out validation without a validation source.

### End-to-end acceptance

- [x] **Foundation.** Follow the [implementation sequence](certificate-1-checkpoint-1.architecture.md#end-to-end-implementation-sequence). Verify existing doctor behavior, offline checks, isolated scoring and the validation task join before long training.
- [x] **Baseline.** Run pinned base inference on the selected task IDs. Save individual fractional scores. Changing a protocol field invalidates reuse. Prove that incompatible or partial caches cannot be compared.
- [x] **Real SFT.** Show finite loss and gradients, changed trainable weights, measured device and validation events during training. Reload the saved model in a fresh process. Confirm the base revision is unchanged.
- [x] **Browser and CLI.** Exercise the [workspace](dashboard-ui.plan.md#checkpoint-1-workspace) from both entry points. Close and reopen during a run. Show loss points without gaps or duplicates. Preserve separate training and validation events at the same step.
- [x] **Analysis.** On a fixed fixture with base task means [0.25, 0.75, 0.5] and candidate [0.75, 0.5, 0.5], expect +8.33 pp and 1/1/1 better/worse/tied. Verify interval endpoints against the pinned reference, including all ties. Reject missing, repeated or mismatched observations.
- [ ] **Manual test.** Run quick end to end first. Then run development, confirm 39 paired tasks and 117 scored attempts per model, inspect regressions, rerun evaluation without training and reproduce the saved report offline. Verify CLI and UI agree. Record real evidence separately from fixtures.
- [ ] **User acceptance.** Present the run IDs, observed gaps and reproduction steps. After explicit user acceptance convert verified behavior into `docs/handbook/mbpp-sft.md`. Do not require a positive gain to accept correct software.

## Training and later research

The trainer should consume the saved split and preparation metadata. Evaluate periodically and at the final step. Track training loss and validation loss separately. If training loss falls while validation loss rises persistently, compare earlier checkpoints on validation tasks. A noisy spike on 39 tasks is weak evidence. Choose the selection rule before looking at the course benchmark. With no validation data, leave the validation series absent.

Use assistant-only cross-entropy for the first comparison across full SFT, LoRA, Spectrum and random selection. Keep the split seed fixed. For each Spectrum budget, sample multiple random module sets matched by module family and trainable parameter count. Record selection seeds independently of training seeds. Keep hardware, precision, tokens and evaluation settings comparable. Report quality, training time, selection overhead, end-to-end time, peak memory and cost. Investigate alternative losses in separate experiments.
