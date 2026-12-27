# Gradient Gym architecture

[Overall plan](todos/overall-plan.md) · [Implementation checklist](todos/README.md)

## First end-to-end checkpoint

The [first release](todos/certificate-1-checkpoint-1.plan.md) must demonstrate base evaluation, full SFT, live losses, fresh checkpoint reload and paired task-level comparison. The [minimum dashboard](todos/dashboard-ui.plan.md#checkpoint-1-workspace) is a release deliverable, but an optional runtime dependency. Use [persisted contracts](todos/certificate-1-checkpoint-1.architecture.md#boundaries-and-persisted-contracts) for CLI and browser parity. Keep the exploratory validation comparison separate from the frozen course benchmark.

## Optional training dashboard

The [UI sub-plan](todos/dashboard-ui.plan.md) defines six views: Overview, Library, Live Training, Experiments, Evaluation and Model Analysis. New run, Operations and Hardware are global controls. CLI and FastAPI call the same typed Python operations for acquisition, preparation, training, evaluation and cleanup. HTTP initiates actions; SSE reports progress. Browser closure does not stop work. Terminal-only use requires neither Node.js nor a running API.

### Resources and operations

- `resources/` owns inventory, immutable source references, acquisition, dependencies and retention. `artifacts/` persists files, fingerprints and manifests. `models/` loads weights; `data/` derives prepared variants without changing sources. Separate model weights, resumable state and adapters with explicit base revisions.
- Resolve Hub IDs to pinned commits, preview missing bytes and disk requirements, then verify staged contents before publishing. Remote workers may fetch the same revision without local download. Keep credentials on the execution host.
- `execution/` supervises durable jobs outside request handlers. Persist operation IDs, idempotency keys and progress even before a run exists. Distinguish measured device diagnostics from later capacity forecasts. Cancel only after worker acknowledgment.
- [Resource cleanup](todos/dashboard-ui.plan.md#storage-and-deletion) defaults to manual review. Recheck ownership, leases, dependency links and protections before removing managed files. Never delete external originals, shared caches or remote repositories. Preserve experiment records and report missing artifacts. Automatic retention is a later opt-in.

### Metrics and results

1. **Capture.** The trainer callback validates sparse Pydantic events with a schema version, run ID, stage ID, increasing per-run event ID, timestamp, step and observed metrics. One writer per run emits status changes and metrics, including distinct training and validation events at the same step.
2. **Persist.** Use per-run SQLite for live ordered events only. In Checkpoint 1.1, finalized manifests, JSONL and Parquet support replay without SQLite. Use the same events for local JSONL exports and optional Trackio or Weights & Biases forwarding. Keep evaluation attempts in Parquet and reference them through the run manifest.
3. **Replay and stream.** FastAPI serves run lists and paginated history with a final event cursor. The SSE endpoint reads committed events after that cursor and honors Last-Event-ID on reconnect. Clients deduplicate by event ID and recover missed events from storage.
4. **Display.** The optional React and TypeScript app in `dashboard/` uses Vite, TanStack Query and Apache ECharts. Plot losses against step within each stage, with validation markers only where measured. Mark stale connections separately from stopped jobs. Show missing telemetry as unavailable.
5. **Compare.** Use the same versioned [statistical results](statistical-evaluation.md) as offline reports. Display comparison eligibility, paired differences and uncertainty scope. Keep different objectives on separate loss axes. Read Spectrum module names, SNR and trainable flags from the selection report. Only display gradients and weight deltas when recorded.

Serve the local dashboard on loopback by default. [Checkpoint 1.2 · Hugging Face Jobs](todos/huggingface-jobs.plan.md) uses an on-demand local monitor that imports validated remote events into the same history and live stream. The CLI and dashboard share expiring stage approvals and reconcile by request key; neither automatically launches follow-up work. Live CUDA and course validation remain pending. Treat the [proposed layout](todos/dashboard-ui.plan.md#proposed-module-ownership) as planned work.

The [statistical evaluation proposal](statistical-evaluation.md) includes worked examples, research references and sample reports.

This design describes the intended system. The first release should carry a small, verifiable task from raw traces through SFT to a paired evaluation. Each later stage should reuse that path.

## Compute providers and offer comparison

[Checkpoint 1.2](todos/huggingface-jobs.plan.md) introduces shared execution contracts and the first remote provider. Resolve a provider per stage, falling back to the recipe default, never to a different machine on failure. Separate catalog read access, paid execution, worker device checks and artifact storage.

[Checkpoint 1.3](todos/runpod.plan.md) adds Runpod and a provider-independent comparison page. One local request fans out to enabled adapters. Each returns scoped, timestamped prices and stock or an independent error. Refresh and selection cannot allocate resources. Revalidate the exact offer before paid confirmation. Runpod additionally requires ownership records, independent expiry and verified termination. The same trainer and experiment records serve all providers.

## Hardware diagnostics

**Python import migration:** The former `gradient_gym.execution.hardware` re-export module has been removed. Import each name from its owner. This is a breaking change for Python callers only; recipe fields, CLI flags and saved records are unchanged.

```python
from gradient_gym.config.models.execution import Execution
from gradient_gym.execution.capabilities import describe
from gradient_gym.execution.devices import select_device
from gradient_gym.execution.diagnostics import check_placement, probe
```

Run `uv sync --extra gpu` and activate the environment. The [execution example](../examples/execution.yaml) shows the defaults. The doctor command reads only the execution section. Command-line options override the corresponding YAML fields.

```bash
gradient-gym doctor examples/execution.yaml
gradient-gym doctor --device mps
gradient-gym doctor --device cuda
gradient-gym doctor --remote
```

Local auto selection tries CUDA then MPS. An unavailable GPU or an explicitly requested unavailable device stops the probe. CPU debugging requires both `device: cpu` and `require_gpu: false`. MPS rejects the optional PyTorch CPU fallback flag. CPU orchestration and data preparation remain normal.

The doctor checks a tiny FP32 model. The remote option validates settings only. Future training workers must resolve the device on the actual worker, print its identity and verify the prepared model with `check_placement` before training. Record the resolved device in the run manifest. A PyTorch MPS checkpoint saved with Transformers can move to CUDA without MLX conversion.

## From recipe to run

The CLI reads one experiment YAML file from `configs/experiments/`. The config loader resolves named model, dataset, training and evaluation settings, then applies explicit experiment overrides. Resolve paths relative to their declaring file. Reject unknown keys, invalid split ratios, duplicate stage names, missing predecessors and incompatible options before loading a model. Save the resolved configuration with secrets removed.

The pipeline executes stages in declaration order. Each stage names its input dataset and parent checkpoint. A stage can depend only on completed predecessors. The CLI, Make wrappers and dashboard use the same runner and resolved recipe.

| Component | Responsibility | Output |
|---|---|---|
| `config` and `schemas` | Parse and validate configuration, examples and stage references | Typed experiment and data contracts |
| `data` | Normalize, deduplicate, split and derive training examples | Versioned dataset and split manifest |
| `models` and `selection` | Load a pinned checkpoint, configure adapters and select trainable modules | Model, tokenizer and selection report |
| `training` | Translate stage settings to TRL and save the resulting checkpoint | Training result and model artifact |
| `evaluation` | Run fixed tasks and compare outcomes by task ID | Per-task records and paired differences |
| `pipeline` | Manage stage dependencies, retries and lineage | Run manifest |
| `tracking` and `reporting` | Consume structured events and results | Terminal progress, metrics and reports |

## Data integrity

`data.split` defines train, validation and test fractions of the source pool, excluding external benchmarks. Require finite ratios in [0, 1], a positive training fraction and a sum of one within numerical tolerance. For grouped splits, allocate whole groups and report realized counts. Reject infeasible allocations. With 1/0/0 and no external validation source, disable validation and reject explicitly requested validation schedules or early stopping.

Assign stable task identifiers before generating examples. Keep related sessions and duplicate traces in the same partition. Honor predefined benchmark splits and flag conflicting assignments. Persist the seed, grouping key, source fingerprints, exclusions and exact assignments. Fit any learned filters on training data alone.

Use validation tasks for tuning. Reserve test tasks for the final comparison. A rejected row should carry an ID and reason. Verify that every prepared SFT example retains supervised tokens after chat formatting and truncation. For preference pairs, check that both alternatives share the same starting context and environment. Record how each preference was decided.

## Loss functions

The [loss design](loss-functions.md) defines the compatibility matrix, terminal errors and reference calculation. A single-stage recipe uses `training.method` and `training.loss`. For a multi-stage pipeline each stage uses the same nested `training` object. Reject ambiguous recipes declaring both forms. Resolve `provider` and `name` through the registry. Native entries configure TRL and custom entries select a PyTorch objective and trainer adapter.

Validate method and options before loading data, check required inputs after collation, then verify loss and gradients in an optional dry run without an optimizer step.

Plan a `src/gradient_gym/losses/` package with an explicit registry of named objectives. Each stage declares its method, target policy, loss and parameter selection separately. Resolve only compatible combinations during configuration validation. Start with the trainer's native SFT cross-entropy and verify parity before enabling a custom implementation.

| Component | Responsibility |
|---|---|
| Data collator | Produce labels with ignored targets marked `-100`, including padding. Expose the actual labels to the inspector. |
| Trainer adapter | Supply method-specific inputs and apply the causal next-token shift exactly once across the whole path. |
| Loss implementation | Declare required inputs, reduction and supported methods. Return a differentiable loss and named diagnostics. |
| Selector | Control trainable parameters independently of token supervision. |

For SFT, normalize summed loss by the total number of supervised targets across the effective batch. Test unequal sequence lengths, gradient accumulation and ignored targets. A future sigmoid DPO objective needs chosen and rejected completion log probabilities for the policy and frozen reference. Reject a preference objective on plain SFT batches before allocating a GPU. Record objective name, version, settings and normalization. Compare task performance across different objectives.

See the [first checkpoint plan](todos/certificate-1-checkpoint-1.plan.md) for the initial recipe and tests.

## Training and extension points

Name the abstract interface `TrainingMethod` and spell out concrete algorithms, such as `SupervisedFineTuning`. Keep established abbreviations for modules (`sft.py`), YAML values (`sft`) and private helpers (`_configure_sft`, `_initialize_sft_trainer`). A **stage** is a step in the pipeline; a **method** is the algorithm it runs. Reserve `SFTTrainer` for TRL.

Both workers call [run_training](../src/gradient_gym/pipeline/training.py) with a prepared run directory. The [registry](../src/gradient_gym/training/registry.py) validates `training.method` and uses `resolve_training_method()` to lazily select the implementation. Only `sft` is registered. [SupervisedFineTuning](../src/gradient_gym/training/sft.py) configures TRL separately from trainer initialization and returns the saved model and performance paths. The coordinator owns retention and upload. See the [training methods plan](todos/training-methods.plan.md) for verification.

Resolve short names through explicit registries. Use a training method, an evaluator and a selector interface as described in [section 7](todos/overall-plan.md#7-abstract-classes-and-interchangeable-modules). Keep task-specific evaluators and private loaders in separate packages.

For SFT → DPO, initialize the trainable policy from the SFT result. Keep the SFT reference frozen for standard DPO, including adapter state. Store base and adapter revisions together. Record selected module names and actual trainable parameter counts so Spectrum can be compared with a matched random control.

## Reproducibility and recovery

[Checkpoint 1.1 · Experiment artifacts](todos/experiment-artifacts.plan.md) uses `<root>/<experiment>/runs/YYYY-MM-DD/HHMMSS_<name>_<short-id>/` with a UTC creation date and full UUID in the manifest. Only dated schema-v1 records are supported. The default root is the ignored `runs/` directory.

The pipeline supplies observations to one logical `ExperimentWriter` per run. The local store publishes verified artifacts before the terminal manifest. `ExperimentReader` discovers manifests, verifies lineage and exposes Arrow tables to CLI, API and notebooks. Evaluations and comparisons have independent dated directories and sealed manifests. No central database is required; DuckDB is optional for offline analysis. Keep reviewed recipes and summaries in `experiments/`. Record the code revision, dependency lock digest, seeds, hardware, tokenizer, chat template, dataset, checkpoint chain and evaluator version.

Mark each stage pending, running, complete or failed. Reuse an output only when its input fingerprints and settings match and the artifact is readable. A failed stage retains diagnostics. A retry starts from the last compatible checkpoint or restarts that stage explicitly.

## Evaluation contract

Run every checkpoint against the same task IDs, tool versions, decoding settings and limits. Retain timeouts and failed calls in the denominator. Report paired improvements and regressions, cost, latency and uncertainty. Block an unqualified comparison when task sets or scoring rules differ. Local reports should remain available if remote tracking is disabled.

### Evaluation records and replay

Resolve the [evaluation configuration](statistical-evaluation.md#11-yaml-configuration) before inference. Freeze the primary metric, comparison family, baseline, grouping, weighting, attempt budget and decision thresholds. Keep the final test split sealed through model selection.

Store one [record per attempt](statistical-evaluation.md#12-one-architectural-decision-i-consider-essential) in the evaluation directory’s `attempts.parquet` (`<run>/evaluations/<UTC-date>/<time>_<name>_<short-id>/`). Key it by run, evaluation ID, checkpoint, training replicate, task and attempt. Include generation seed, group ID, outcomes, failure reason, latency, cost and token counts. The manifest identifies the dataset, split, model, evaluator, tools and decoding revisions. Distinguish a recorded failure from a missing observation. Reject duplicates and incomplete pairs before comparison.

### From attempts to decisions

| Component | Planned contract |
|---|---|
| `evaluation/metrics` | Reduce attempts within task for expected success, consistency and pass@k. Preserve denominators and retry budgets. |
| `evaluation/comparison` | Join by task across compatible checkpoints. Retain wins, losses, ties and per-seed summaries. |
| `evaluation/statistics` | Estimate candidate minus baseline. Use the same sampled IDs for both checkpoints, resampling whole groups when tasks share a source. Recompute the metric on each draw. |
| `evaluation/decisions` | Assess practical gains, regression limits and cost separately. Compare the correct one-sided bound with the prespecified non-inferiority margin. |
| `reporting` | Render terminal, Markdown, HTML and plots from one versioned comparison result. Replay from stored records without inference. |

The MBPP course and development profiles use 5,000 paired task draws and fractional test scores per attempt. For other studies default to 10,000 seeded paired draws and a 95% percentile interval for task sampling conditional on the checkpoints. Report the independent unit, group count, weighting, seed and scope. Show individual training runs separately. Later, use crossed resampling of training replicates and tasks for method claims, preserving any deliberate pairing across runs.

Use exact McNemar only for independent binary pairs with one outcome per checkpoint per unit. Skip incompatible tests with a reason. Keep bootstrap draw shares separate from p-values. Record raw and adjusted p-values, correction family and effect units. Mark relative changes undefined for a zero baseline. Use pilot data for power planning before final evaluation.
