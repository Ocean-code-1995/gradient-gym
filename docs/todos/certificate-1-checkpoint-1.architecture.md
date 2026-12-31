# Certificate 1 · Checkpoint 1 — Implementation architecture sub-plan

[Parent checkpoint](certificate-1-checkpoint-1.plan.md) · [Project architecture](../architecture.md) · [Loss design](../loss-functions.md)

**Status — Proposed.** Use this guide when deciding where code belongs during the first implementation. The parent plan owns the experiment recipe and acceptance criteria. After implementation, move the proven conventions into permanent developer documentation and keep this page as a record of the original design.

## Scope and boundaries

Later proposal: [1.2.16 reliability boundaries](../architecture.md#experiment-reliability) extend the original design with local scoring recovery, pre-update validation and optional attempt diagnostics. See the [three PR plans](README.md#checkpoint-1216--experiment-reliability) for acceptance criteria.

The first data gate covers validated, partitioned and tokenized MBPP data through `validate`, `prepare` and `inspect-data`. The checkpoint itself ends with a live full-SFT run and replayable paired comparison through CLI and dashboard. The diagram and module map below detail the data gate.

```mermaid
flowchart TD
    CLI["CLI commands"] --> P["Pipeline orchestration"]
    API["Python callers"] --> P
    P --> C["Configuration and loss compatibility"]
    P --> L["Dataset loaders"]
    P --> V["Validation and preprocessing"]
    V --> S["Typed trace schemas"]
    P --> D["Partitioning and leakage checks"]
    P --> T["Training template, tokenizer and collator"]
    T --> M["Supervision checks"]
    P --> I["Inspection and statistics"]
    P --> A["Artifact storage"]
    L --> H["Hub or JSONL"]
    A --> F["Local files"]
```

The CLI reads arguments, calls the application layer and renders results. Pipelines coordinate work and return typed results. Core calculations never print, prompt or depend on a terminal. Keep access to the Hub, filesystem, tokenizer and hardware behind narrow interfaces so offline tests can supply fixtures.

## Proposed module map

Create files as each responsibility becomes useful. Keep small, related functions together until they have distinct reasons to change. The names below are suggested destinations.

```text
src/gradient_gym/
├── __main__.py
├── cli/
│   ├── main.py
│   ├── commands/       validate.py, prepare.py, inspect_data.py, doctor.py
│   └── console/        errors.py, tables.py, progress.py
├── config/
│   ├── loader.py
│   ├── resolver.py
│   └── models/         experiment.py, model.py, dataset.py, splitting.py,
│                       tokenization.py, execution.py, training.py, loss.py
├── schemas/            messages.py, tools.py, traces.py, examples.py
├── data/
│   ├── loaders/        base.py, huggingface.py, jsonl.py
│   ├── validation/     traces.py, tool_calls.py, duplicates.py, leakage.py
│   ├── preprocessing/  normalization.py, filtering.py, deduplication.py
│   ├── splitting/      base.py, grouped.py, random.py, predefined.py
│   ├── tokenization/   chat_template.py, tokenizer.py, masking.py, collator.py
│   └── inspection/     dataset_statistics.py, token_inspector.py, quality_report.py
├── losses/             specification.py, registry.py, compatibility.py
├── execution/          devices.py, capabilities.py, diagnostics.py
├── pipeline/           validation.py, preparation.py, inspection.py
├── artifacts/          manifest.py, fingerprints.py, storage.py
└── exceptions.py
```

Keep example recipes under `configs/experiments/`. Mirror the implemented packages under `tests/unit/`. Put command and pipeline tests under `tests/integration/` and small synthetic JSONL samples under `tests/fixtures/`.

## Component contracts

| Boundary | Design |
|---|---|
| Configuration | Parse YAML and explicit overrides into strict Pydantic models. Reject unknown fields. Validate ratios locally and check dependencies between the split, validation schedule, method and loss once the recipe is resolved. |
| Data schemas | Represent role-specific messages as a discriminated union. Validate `ToolDefinition`, `ToolCall` and `AgentTrace` independently of the experiment settings. |
| Loading | A `DatasetLoader` protocol lets `HuggingFaceDatasetLoader` and `JsonlDatasetLoader` return the same dataset representation. Record source identity and revision. |
| Validation | Return a `DatasetValidationResult` with counts and structured issues. A duplicate report identifies affected rows. Only an explicit preprocessing policy removes them. |
| Partitioning | `DatasetSplitter.split` returns `DatasetPartitions` with optional validation and test sets. Persist requested ratios, actual counts, grouping key, seed, source fingerprint and assignments. |
| Tokenization | Share the effective training template, truncation and collator between preparation and inspection. Compare the final labels with TRL on a reference fixture. |
| Losses | Resolve provider and name, verify method and input compatibility, and report supported alternatives. Numerical objectives and gradient checks belong to training. |
| Artifacts | Save prepared partitions, configuration, manifests and quality reports. Check fingerprints before loading artifacts for inspection. |

The preparation pipeline should read in execution order. Resolve the recipe, load and validate traces, apply declared transformations, assign groups, verify isolation, tokenize, check supervision and persist the result. Pass dependencies into the pipeline so each stage can be tested independently.

For MBPP, keep every solution to the same task together. The default profile reserves 39 of 385 task IDs for validation. The all-data profile creates no internal holdout. Neither profile uses course benchmark problems for early stopping. Inspect final token labels for the whole dataset and sample only the rendered display.

## Engineering conventions

- Use descriptive names such as `validate_split_ratios`, `find_duplicate_traces` and `calculate_supervision_ratio`. Give shared code a domain-specific home. Keep established ML terms such as SFT, logits and `input_ids`.
- Annotate every production function and method, including private helpers and return values. Use typed result objects for multi-field returns.
- Write Google-style docstrings for public modules, classes and functions. Explain assumptions, non-obvious units, return values and exceptions. Cite the definition or paper for mathematical methods.
- Use Pydantic for external contracts, frozen dataclasses for internal results, protocols for interchangeable implementations and functions for stateless calculations. Introduce classes when dependencies or state justify them.
- Review modules around 300 lines and functions around 40–50 lines for mixed responsibilities. Treat these as review prompts. Keep a cohesive implementation together when splitting it would obscure the logic.
- Raise domain errors at the boundary that detects the problem. Examples include `IncompatibleLossError`, `DatasetLeakageError` and `InvalidSupervisionMaskError`. Include a field path or task ID, reason and corrective action. The CLI renders to stderr and returns a nonzero exit status.

```python
from collections.abc import Sequence


def calculate_supervision_ratio(labels: Sequence[int], ignore_index: int = -100) -> float:
    """Calculate the supervised fraction of the supplied label positions.

    Args:
        labels: Collated labels, including any supplied padding.
        ignore_index: Label excluded from the training loss.

    Returns:
        Fraction of positions with a supervised target.

    Raises:
        ValueError: If no labels were supplied.
    """
    if not labels:
        raise ValueError("Expected at least one label.")
    return sum(label != ignore_index for label in labels) / len(labels)
```

## Existing hardware prototype

Execution settings live in `config/models/execution.py`, resolution in `execution/devices.py`, hardware identification in `execution/capabilities.py` and placement checks in `execution/diagnostics.py`. `cli/doctor.py` distinguishes local probes from unverified remote settings. See the [import migration](../architecture.md#hardware-diagnostics).

## End-to-end implementation sequence

The [parent acceptance checklist](certificate-1-checkpoint-1.plan.md#acceptance-checklist) defines completion. Build a thin path through existing package boundaries, not a general plugin framework. Steps 1.0–1.9 remain the **data foundation**, not the end of Checkpoint 1.

| Increment | Deliverable and verification |
|---|---|
| A · Foundation and feasibility | Keep doctor tests passing; add offline CI, Ruff, mypy, pytest and a shared CLI. Separate core, data, training, evaluation, dashboard and development dependencies; lock compatible versions. Start with one recorded synthetic run and a known fractional-score pair. Verify the MBPP task join, isolated evaluator interface and one real model/tool round trip on the chosen target before building a large UI. |
| B · Prepare | Implement 1.1–1.9 below, moving native loss compatibility ahead of model loading. Verify the pinned TRL label fixture and an offline CLI/API equivalence test. |
| C · Baseline and replay | Implement task loading, inference adapter, isolated tool execution and per-attempt scoring. Run the unchanged base on fixed development IDs. Verify comparison math with a synthetic candidate before training. |
| D · Train and stream | Connect native TRL SFT, callbacks and final artifact reload to the same runner. Show actual loss points in the browser during the quick run, then verify a fresh process can load the result. |
| E · Compare and iterate | Reuse the evaluator with the saved candidate. Render the paired report in both interfaces. Restart, retry only evaluation and replay offline. Run the development profile after the quick checks pass. |

### Boundaries and persisted contracts

- Start with local PyTorch MPS or CUDA for training and compatible Transformers inference. Verify the target rather than assuming a local GPU fits. Use a separately isolated, stateful Python tool worker per attempt. Confirm the tool protocol and hard isolation on the intended host early. Remote Jobs are an explicit alternative, not a silent fallback or a prerequisite for local development.
- `pipeline/experiment.py` coordinates preparation, baseline, SFT and comparison. `training/sft.py` binds native TRL; `tracking/` persists sparse events before publishing; `evaluation/` owns benchmark loading, harness, scoring and paired analysis; `reporting/` renders one result; `api/` and `cli/` only adapt operations. Keep the worker independent of HTTP request lifetime.
- Under the [dated run directory](experiment-artifacts.plan.md#identity-and-layout) persist resolved configuration, split manifest, dataset report, stage status, final model and an event history keyed by run and monotonically increasing event ID. Each event includes schema version, stage, step, timestamp and observed metrics. Retain raw logged values, logging window and validation cadence.
- Use `evaluations/<evaluation_id>/` inside the run for an immutable protocol manifest, `attempts.parquet`, `comparison.json` and `report.md`. Link reused baseline records by ID and digest. Key attempts by evaluation, model role/revision, task and repetition. Record seed, tests passed/total, fractional score, failure and elapsed time. Never treat a missing attempt as a measured zero.
- Exercise restart, stale requests, incompatible runs, cancellation, worker failure and insufficient memory with fixtures. Record live target verification separately from deterministic tests. No publication or paid runs without explicit authorization.

## Review sequence

| Step | Deliverable | Verification |
|---|---|---|
| 1.0 | Package conventions, hardware refactor, uv, Ruff, mypy, pytest, coverage, pre-commit and CI | Existing doctor behavior retained. CPU-only checks pass without secrets. |
| 1.1 | Typed YAML configuration and overrides | Reject invalid ratios and unknown keys. |
| 1.2 | Message, tool and trajectory schemas | Accept valid multi-turn traces and identify malformed calls. |
| 1.3 | Hub and JSONL loaders | Both produce equivalent rows on a shared fixture. |
| 1.4 | Validation and preprocessing | Report duplicates without mutation and count every exclusion. |
| 1.5 | Grouped splitting and leakage checks | Shuffling input rows preserves assignments. Test 90/10 and 100/0. |
| 1.6 | Tokenization and loss masking | Check tool results, padding, end markers and truncation against final labels. |
| 1.7 | Inspection CLI and reports | Confirm sampled output and dataset-wide counts agree with fixtures. |
| 1.8 | Loss compatibility registry | Reject incompatible recipes before model loading and give a valid alternative. |
| 1.9 | Artifact persistence and integration | Run all three [parent acceptance commands](certificate-1-checkpoint-1.plan.md#acceptance-checklist) and reproduce the manifest from a clean run. |

Expose the planned checks through `make install`, `make format`, `make lint`, `make typecheck`, `make test`, `make test-cov` and `make check`. Keep normal tests deterministic, offline and CPU-only. Mark GPU, live Hub and external integration tests for explicit opt-in.

Include the full-SFT trainer, base and candidate inference, task-level statistics and [minimum dashboard](dashboard-ui.plan.md#checkpoint-1-workspace) now. Defer additional trainers, Spectrum, general remote orchestration and the full dashboard backlog.
