# Checkpoint 1.1 · Experiment persistence, lineage and analytics

**Implemented locally — offline checks passed, acceptance pending.** [Roadmap](README.md) · [Architecture](../architecture.md) · [Local workflow](../handbook/mbpp-sft.md) · [Next: 1.2 Hugging Face Jobs](huggingface-jobs.plan.md)

## What changes

Today a run is a UUID directory. Preparation, training and scoring choose their own filenames, and history depends on SQLite. Given two runs, it takes several files to establish whether they used the same data, hardware and scoring rules.

After 1.1, select a folder, name the experiment and run, and train as usual. Copy a completed experiment to another machine and answer: what changed, which results are comparable, how long did each stage take, and can the comparison be recomputed without training, inference or a database service?

**Scope:** local persistence, live events, portable history, analytical exports, storage controls and comparison browsing. No new trainers, persistent central catalog, compulsory DuckDB, remote execution or cloud writes. Examples are proposed interfaces and synthetic data, not shipped behavior or measurements.

## Identity and layout

An **experiment** groups a question and its runs. A **run** is one execution, including its seed and provenance. An **evaluation** measures a frozen checkpoint. A **comparison** derives results from named evaluations. An **artifact** is a file or immutable external reference owned by one of these records.

Use one UTC date directory, then `HHMMSS_<slug>_<short-id>`. The time sorts siblings; the full UUID in the manifest is authoritative. Grouping by day keeps multiple runs from the same session together without a year/month/day hierarchy.

```text
<output-root>/
└── mbpp-layer-selection/
    ├── experiment.json
    ├── README.md
    ├── runs/
    │   ├── 2026-07-15/
    │   │   ├── 143052_full-sft_a84f21bc/
    │   │   └── 161214_lora_c72e92fa/
    │   └── 2026-07-16/
    │       ├── 110322_spectrum_f831b12d/
    │       └── 134501_random_32b517ae/
    └── comparisons/
        └── 2026-07-18/
            └── 100000_selection-study_d370243a/
                ├── manifest.json
                ├── comparison.json
                ├── results.parquet
                └── report.md
```

Inside `runs/2026-07-15/143052_full-sft_a84f21bc/`:

```text
manifest.json                         # authoritative run record
summary.json                          # derived overview
README.md                             # human-readable summary
config/
  requested.yaml    resolved.yaml    overrides.json
environment/
  hardware.json     software.json    git.json
data/
  dataset.json      split.json       quality.json    fingerprints.json
training/
  metrics.parquet   parameters.json  performance.json
checkpoints/
  manifest.json     final/
evaluations/
  2026-07-16/
    084312_mbpp_b9246a21/
      manifest.json     protocol.json       attempts.parquet
      task_scores.parquet   comparison.json   report.md
logs/
  events.jsonl      errors.jsonl     training.log
.live/
  events.sqlite                       # operational only; not needed for replay
```

- Derive each date and time from that record’s own immutable `created_at`, never completion, filesystem mtime or display timezone. The example evaluation happens the next day. Crossing midnight, retrying an identical request or renaming a display label must not move a run.
- Generate safe path components, reject traversal and symlink escapes, reserve directories exclusively and extend the ID prefix on collision. Never overwrite a sibling. Use relative artifact paths. Discover via `*/runs/*/*/manifest.json`, not recursive scans of model files. Filter dates using manifest timestamps, start inclusive and end exclusive.
- Preserve the ignored project `runs/` as default output root; keep tracked `experiments/` for curated material. Precedence: explicit CLI or approved UI root → recipe → `GG_HOME` → default. Resolve once on the coordinator and pass the absolute root to subprocesses. Preview the final path and check writability, free space and Git exposure before launch.
- Read legacy `runs/<uuid>/` in place, including existing evaluation references and CLI IDs. No forced migration. Use versioned readers; flag missing legacy values as unknown. Disambiguate conflicting IDs across roots rather than silently picking a copy.
- Create only populated directories. A later evaluation owns a new immutable child manifest referencing the run and checkpoint digest. Discover children separately; do not rewrite a sealed parent or hash its growing evaluations directory.

## Contracts and time

Validate records with strict versioned Pydantic models. Proposed run manifest excerpt:

```json
{
  "schema_version": "1.0",
  "experiment_id": "1fcd4ee9-2227-4d2c-8dcb-28f23ef89144",
  "run_id": "a84f21bc-12f0-4df0-bfad-b8e852ae5747",
  "run_name": "full-sft",
  "status": "succeeded",
  "created_at": "2026-07-15T14:30:52.381Z",
  "started_at": "2026-07-15T14:31:08.124Z",
  "completed_at": "2026-07-15T14:43:12.872Z",
  "duration_seconds": 724.748,
  "training": {"method": "sft", "selection": "full", "seed": 42},
  "artifacts": [{"path": "training/metrics.parquet", "format": "parquet",
                 "schema_version": "1.0", "size_bytes": 48291, "sha256": "<digest>"}]
}
```

Store timezone-aware ISO 8601 UTC timestamps. Track creation, submission, worker start, training start/end, evaluation start/end and terminal time **per applicable record and attempt**. Keep later evaluations outside original run duration. Use a monotonic clock for elapsed seconds on one host. Distinguish queue, setup, optimizer, validation, save, evaluation and total time; never infer billable minutes from training time. Missing is not zero.

| Record | Required when applicable |
|---|---|
| Identity | Full IDs, parent run, source checkpoint, hypothesis, description, tags, status, sanitized failure and schema versions |
| Code and runtime | Git SHA, branch, dirty flag, bundle and lock digests, package versions, OS, provider, job ID, image digest, CPU, RAM, actual device, GPU memory, CUDA and driver |
| Inputs | Requested and effective settings, overrides, model/tokenizer/data revisions, fingerprints, transformations, exact task assignments, split seed, counts, rejects, duplicates, lengths, truncation, supervised tokens, prompt, template and tool versions |
| Training | Method, objective, optimizer, schedule, effective batch, seeds, dtype, selected modules, trainable/frozen counts, losses, gradient norms, throughput, peak bytes, time and estimated vs actual cost with currency |
| Evaluation | Protocol hash, checkpoint and baseline identity, benchmark, generation settings, attempts, test counts, failures, latency, paired effect, interval, resampling method, seed, draws and analysis version |

Redact secrets before serialization, including requested YAML, Git URLs, exceptions and logs. Do not dump environment variables or raw examples into metadata. Store essential provenance even when optional large files are disabled. Mark local, external, deliberately omitted and missing artifacts distinctly.

## Writer, reader and storage

```mermaid
flowchart LR
    P[Preparation, training, evaluation] --> W[ExperimentWriter]
    W --> V[Validate and fingerprint]
    V --> S[ArtifactStore]
    S --> F[Local files]
    S -. Checkpoint 1.2 .-> H[Private remote objects]
    F --> R[ExperimentReader]
    R --> UI[Dashboard and CLI]
    R --> N[Arrow and notebooks]
```

Proposed ownership under `src/gradient_gym/` (create modules as needed):

```text
artifacts/
  writer.py    reader.py    manifest.py    layout.py
  storage.py   fingerprints.py
  stores/      base.py   local.py          # huggingface.py in 1.2
schemas/artifacts/
  experiment.py   run.py   environment.py   dataset.py   checkpoint.py   evaluation.py
tracking/      events.py   metrics.py   callbacks.py
reporting/     summaries.py   markdown.py
```

The pipeline owns execution and statistical choices. The writer owns one run’s lifecycle and validated publication, not model loading or scoring. Workers submit typed observations to one logical writer. The store handles bytes and paths; the reader handles discovery, verification and version translation. No global mutable output path. CLI, Python and FastAPI share these operations.

### Proposed usage

```yaml
experiment:
  name: mbpp-layer-selection
  run_name: full-sft
  description: Establish a full-weight baseline.
  tags: [baseline, sft, qwen3]
  seed: 42
artifacts:
  output_dir: ./runs
  save:
    checkpoints: true
    prepared_dataset: false
    raw_predictions: false
```

```bash
gradient-gym run configs/experiments/mbpp-local-quick.yaml --profile quick --output-dir ./runs
```

Retention controls apply after required work completes. Keep temporary inputs for in-flight evaluation and explicitly requested resume; never delete existing user data. Warn before disabling inspection or re-evaluation that needs omitted files.

```python
from gradient_gym.artifacts import ExperimentReader, ExperimentWriter, write_experiment

# One-shot import of completed observations, using the same validation and layout.
imported = write_experiment(root_dir="./runs", experiment="mbpp-layer-selection",
                            run_name="imported-baseline", config=config,
                            metrics=metrics, evaluation=evaluation)

# Separate managed run. Callbacks emit the following kinds of observations.
with ExperimentWriter(root_dir="./runs", experiment="mbpp-layer-selection",
                      run_name="full-sft", seed=42, tags=["baseline", "sft"]) as writer:
    writer.log_config(config)
    writer.log_environment(environment)
    writer.log_dataset(dataset_report)
    writer.log_split(split_manifest)
    writer.log_model(model_metadata)
    writer.log_metrics(stage="training", step=50, loss=0.4821, gradient_norm=1.42)
    writer.log_metrics(stage="validation", step=50, loss=0.5104)
    writer.register_checkpoint(checkpoint_path)
    writer.log_evaluation(evaluation)
    writer.log_comparison(comparison)

reader = ExperimentReader(root_dir="./runs")
runs = reader.list_runs(experiment="mbpp-layer-selection", method="sft",
                        status="succeeded", created_after="2026-07-01",
                        created_before="2026-08-01")
run = reader.get_run(writer.run_id)
metrics_table = reader.read_metrics(writer.run_id)
scores = reader.read_task_scores(run_id=writer.run_id, evaluation_id=evaluation_id)
```

Also expose `list_experiments()` and explicit integrity verification. Return Arrow tables with optional Pandas/Polars conversions. Imports must identify their origin and unknown fields, not invent measurements.

## Live writes, recovery and analytical layers

```mermaid
flowchart TD
    W[Writer] --> DB[Run-local SQLite transactions]
    DB --> API[FastAPI history and SSE]
    API --> UI[Live loss curves]
    DB --> J[Periodic ordered JSONL export]
    J --> P[Validated metrics Parquet]
    A[Raw attempt records] --> Q[Task scores Parquet]
    Q --> C[Versioned comparisons and intervals]
    P --> F[Finalize manifest and summary]
    C --> F
    F --> R[Reader: offline reports and historical UI]
```

1. **Observations.** Keep SQLite for live transactions and concurrent readers. Order by persisted cursor; reject conflicting duplicates using run, stage, attempt and event identity, not step. Periodically export committed ranges, preserving timestamps, validation cadence and logging windows. Recover from the last durable cursor; never append duplicates.
2. **Validated tables.** Compact into Parquet at stage boundaries, not per step. Keep raw fractional test counts, failures and generation seeds in attempts. Missing attempts are not zero. Include IDs, schema versions and units in tables. Retain independent training and validation rows at shared steps.
3. **Derived insights.** Generate task means, summaries, paired comparisons, intervals, plots and Markdown from validated records. Reanalyzing 5,000 draws with 10,000 creates a new comparison referencing the original inputs and code version, not a new inference job. Reject incompatible protocols and distinguish task uncertainty from seed variability.
4. **Commit and recover.** Stage writes on the same filesystem, verify digests and row counts, atomically replace complete files, then publish the terminal manifest last. Never advertise partial output as successful. Preserve failed/cancelled states and sanitized errors; re-raise original exceptions. Detect dead workers before marking interrupted. Resume finalization idempotently; new execution attempts get separate IDs. Do not rely on context-manager exit after a crash.
5. **Portable replay.** Final records are the files, not SQLite. A copied run without `.live/` must support history, metrics and available reports. Flag missing dependencies and checksum failures; refuse unsupported schema versions without destructive migration. No persistent SQL catalog. In 1.2 synchronize immutable objects and uniquely identified events, never a live SQLite file.

Optional notebook query (DuckDB in memory, not a runtime dependency):

```python
import duckdb

with duckdb.connect(":memory:") as db:
    result = db.sql("""
        SELECT run_id, stage, count(loss) AS observations, min(loss) AS min_loss
        FROM read_parquet('runs/*/runs/*/*/training/metrics.parquet',
                          union_by_name = true)
        GROUP BY run_id, stage
    """).arrow()
```

The glob illustrates the date level for a clean finalized export. For a mixed or interrupted workspace, pass only files verified by the reader. Do not compare minima across different loss definitions.

## Dashboard wireframes

Follow the [dashboard design system](dashboard-ui.plan.md#design-system). Numbers and future training strategies below are illustrative; the Explorer reads available records and does not enable new trainers.

```text
New experiment / Storage                                      ⓘ
Experiment   MBPP Layer Selection        Run name  Full SFT
Tags         baseline, sft               Seed      42
Output root  Local runs ▾                         [Preview layout]
             mbpp-layer-selection/runs/2026-07-15/143052_full-sft_a84f21bc/
Metadata and metrics   Always saved
[x] Final checkpoint   [ ] Prepared data   [ ] Raw predictions
Estimated 3.8 GB · 42 GB free                    [Review experiment →]
```

Only select approved root IDs through the browser. Validate containment on the backend. Preview the resolved date, retention effects, warnings and unknown sizes before submitting. Preserve the exact root and run ID after a refresh.

```text
Experiment Explorer                            [+ New experiment]
[Search name or tag…] [UTC date range ▾] [Method ▾] [Status ▾]
MBPP Layer Selection · 4 runs               [Verify] [Compare 4 →]
     UTC date/time    Selection   GPU     Score   Train    Cost
[x]  Jul 15 14:30     Full        A100    61.2%    12m    $0.50
[x]  Jul 15 16:12     LoRA        A100    59.8%     8m    $0.34
[x]  Jul 16 11:03     Spectrum    A100    63.1%     7m    $0.30
[x]  Jul 16 13:45     Random      A100    57.4%     7m    $0.30

Score vs training cost (USD)              [Table] [Export report]
  63% | ● Spectrum
  61% |                                      ● Full
  60% |         ● LoRA
  57% | ● Random
      +--------------------------------------------------------
       0.30                                  0.50
```

Run detail links back to source, configuration, split, checkpoints, evaluations and integrity status. Show comparison eligibility and reasons for exclusions. Select one compatible evaluation per run. Label estimates separately from billed costs. Use typed ⓘ help, accessible tables, keyboard focus, both themes, reduced motion and narrow layouts. Validate transport payloads before updating state. Preserve raw loss points, distinguish missing from zero and ignore late updates after switching runs.

## Implementation and acceptance checklist

- [x] **1 · Contracts and layout.** Freeze schema v1, time semantics, path precedence and retention defaults. Test UTC midnight, offset normalization, same-second collisions, traversal, unsafe roots and date range boundaries with a controlled clock.
- [x] **2 · Writer.** Implement local store, context manager and one-shot import. Route preparation, trainer callbacks, evaluation and reports through the writer. Test redaction, cancellation, disk failure, interrupted exports, atomic finalization and retries.
- [ ] **3 · Reader.** Test old UUID folders, dated folders, corrupt artifacts, unknown versions, orphaned references and portable replay without SQLite. Ensure old runs remain unchanged.
- [x] **4 · Analytics.** Verify JSONL ordering, Arrow schemas, Parquet round trips and paired results against the existing fixture. Recompute under a new analysis ID without overwriting previous reports.
- [ ] **5 · CLI and UI.** Exercise equivalent root selection, time filters, retention preview, Explorer, comparison and exports. Test reconnect gaps, duplicates, out-of-order events, shared steps, empty states, accessibility and browser resizing. Run Python checks, dashboard build and offline browser fixtures.
- [x] **6 · Manual walkthrough.** Create two synthetic runs on one UTC day. Re-evaluate a saved fixture on the next day. Confirm two sibling folders and a separately dated evaluation, unchanged original manifest, one record per event and identical replay after copying without live state. Load a legacy Quick run read-only. Record evidence separately from hardware tests.
- [ ] **7 · Handoff.** Record tested commands, limitations and decisions. After explicit acceptance, publish `docs/handbook/experiment-artifacts.md`, cross-link it and update the roadmap. Hand the verified contracts to 1.2.

**Implementation decisions.** Keep full UUIDs independent of folder names. Default to retaining prepared data for existing inspection and re-evaluation; disabling this removes the generated copy after terminal processing and disables dependent operations. Explicit prepare jobs retain their requested output. No raw model predictions in 1.1. Commit each live observation to SQLite and periodically export ordered events; seal on exit. Keep recoverable operational state separate from portable artifacts. Compare compatible task protocols and export results locally; no DuckDB dependency. Historical imports cannot reconstruct unrecorded provenance. Keep remote adapters outside this checkpoint.


## Verification and handoff

- `make check`: 26 tests, lint, formatting, types and offline lock verification passed. `npm --prefix dashboard run build` passed with dependency directive and bundle-size warnings.
- CLI: ran `gradient-gym run configs/experiments/mbpp-local-quick.yaml --profile smoke --output-dir <temporary-root>`, verified a UI-created run with `gradient-gym verify <id> --output-dir <temporary-root>`, and replayed an existing legacy Quick evaluation read-only.
- Browser: `gradient-gym dashboard --output-dir <temporary-root>` adds a second approved root. Selected it, launched two named smoke jobs, refreshed during execution and after completion, verified both, filtered history, compared at 10,000 draws and downloaded a separate 5,000-draw Markdown report. Checked light and dark modes, 375 px layout, legacy Quick detail and incompatible experiment exclusion.
- [Integration fixture](../../tests/integration/test_analytics.py): created same-day siblings and a next-day child from recorded attempts with a controlled clock. Verified unchanged parent, ordered events, replay after copying without live state, distinct comparison IDs and refusal of damaged inputs. [Writer fixtures](../../tests/unit/artifacts/test_records.py) cover failed export, retry, cancellation, interrupted process groups, retention and schema refusal.
- `gradient-gym compare <evaluation-job-id> [another-id] --draws 10000` publishes a separate report. This is a side-by-side comparison against each run’s base, not a significance test between candidates. `gradient-gym recover <id>` is for the original host only; it checks the local process group before retrying publication or marking interruption. It does not resume training.
- Limits: synthetic runs exercise persistence, not GPU training, hardware telemetry or fresh inference. Local costs and predicted output size are unknown; no cost scatterplot until measured data exists. The Explorer lists pipeline jobs; use the Python reader for standalone imports and the comparisons folder for earlier exports. Recovery requires original live state. Broader browser fault injection (event gaps and reordering), accessibility audit and orphaned-source testing remain open. Keep the handbook and remote jobs gated on acceptance.
