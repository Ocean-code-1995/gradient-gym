# Evaluator refactoring — Local benchmark execution

**Merged in #21 · Awaiting acceptance · Approved from `0e4d466`.** Start after the [data pipeline refactoring](data-pipeline-refactoring.plan.md), which follows PR 09 of the [engineering quality series](engineering-quality/README.md). This is not a tenth plan in that series.

## Decision

Introduce one new first-class interface: `Evaluator`. Its job is to run **one model against one benchmark** and emit observations. Start with `MBPPEvaluator`. Do not add an evaluation reader, writer or data pipeline class for symmetry.

| Existing responsibility | Keep |
| --- | --- |
| Data preparation | [prepare()](../../src/gradient_gym/pipeline/preparation.py) and the [data modules](../../src/gradient_gym/data/) currently form a functional pipeline. Reuse the verified task and tool inputs from the preceding data refactor; do not depend on SFT tokenization internals. |
| Training | [TrainingMethod](../../src/gradient_gym/training/base.py) is an ABC. `SupervisedFineTuning` implements it. |
| Experiment storage | [ExperimentWriter](../../src/gradient_gym/artifacts/writer.py) and [ExperimentReader](../../src/gradient_gym/artifacts/reader.py) already support evaluation logging, verification and task-score retrieval. |
| Statistical comparison | [Paired comparison](../../src/gradient_gym/evaluation/comparison/paired.py) and [replay](../../src/gradient_gym/pipeline/analysis.py) operate on recorded data without loading models. |

**Before:** `harness.evaluate(path, folder, role, job)` reads artifacts, loads a model, executes tasks, saves partial results and emits progress. Adding a benchmark would couple its rules to the storage layout.

**After:** the worker supplies verified tasks and an isolated model runtime. The evaluator owns benchmark behavior. The worker records each observation and publishes complete results only after validation. A structural Python `Protocol` lets tests substitute a fake evaluator without inheriting runtime or storage behavior.

## Module ownership

```text
src/gradient_gym/
├── evaluation/
│   ├── base.py                  # Evaluator protocol
│   ├── contracts.py             # Typed inputs and observation values
│   ├── evaluators/
│   │   └── mbpp.py              # MBPPEvaluator: prompt, generation, tool turns
│   ├── protocol.py              # Reproducibility fingerprint, not the interface
│   ├── scoring.py               # MBPP test selection and scoring policy
│   ├── sandbox.py               # Isolated Python execution
│   ├── seeds.py                 # Deterministic attempt seeds
│   ├── baseline.py              # Existing baseline reuse checks
│   ├── course.py                # External course result import only
│   └── comparison/paired.py     # Paired estimates, intervals, report and replay
├── pipeline/
│   ├── experiment.py            # Base → training → candidate orchestration
│   ├── worker.py                # Dispatch an isolated stage
│   └── evaluation.py            # Bridge verified inputs, runtime, progress and files
└── artifacts/                   # Existing storage, manifests and verification
```

Move behavior out of `harness.py` rather than maintaining two execution paths. Keep the dependency direction pipeline → evaluation; no evaluator imports pipeline, CLI or API. Keep pure metrics as functions. Extract a metrics or bootstrap module only when a real caller needs that separation.

## Example contract (illustrative worker loop)

```python
from collections.abc import Iterator
from typing import Protocol

class Evaluator(Protocol):
    def evaluate(self, context: EvaluationContext) -> Iterator[Observation]:
        """Yield one validated observation per task attempt for one model."""
        ...

# Within one worker process; no second model is loaded here.
evaluator: Evaluator = MBPPEvaluator()
for observation in evaluator.evaluate(context):
    record_attempt(observation)  # worker-side adapter; progress and partial output
```

`EvaluationContext` carries a model/tokenizer runtime, verified task inputs, tools, model role, frozen protocol and cancellation callback. It must not expose experiment directories. Settings come from the same resolved protocol for both roles. Validate task tests before loading weights. Check cancellation before each attempt. Use a fresh sandbox per attempt.

Prefer an iterator to a single final result so interrupted runs retain progress. Keep an optional typed `EvaluationResult` as a data value only if aggregation needs it. Do not create a service class for it. Preserve the existing stored fields: role, task ID, attempt, seed, passed, total, score, error, seconds and protocol digest. Keep MBPP-specific counts out of a future universal metric contract until a second benchmark establishes what is shared.

```text
verified tasks + shared protocol
    ├── base worker → MBPPEvaluator → base.json (or verified baseline reuse)
    └── SFT worker  → MBPPEvaluator → sft.json
                         │
          complete, matching task/attempt pairs
                         ↓
          paired comparison → report + sealed child evaluation
```

Example: if the base passes 2/4 tests and SFT passes 3/4 on one task with one attempt, its paired gain is +25 percentage points. This is one observation, not evidence of overall improvement. Average repetitions within each task before resampling tasks. Keep Quick diagnostic, preserve the [statistical design](../statistical-evaluation.md), and do not conflate task uncertainty with variation across training seeds.

## Implementation checklist

- [x] **Characterize current behavior.** Capture synthetic base and SFT attempts, generated prompt and tool behavior, seeds, scores, errors, progress and stored records. Test the shown example remains scored. Compare deterministic fields, not elapsed time.
- [x] **Define the boundary.** Introduce typed inputs and observations plus a minimal `Evaluator` protocol. Exercise it with a fake runtime without GPU, Docker, Hub access or eager model-library imports.
- [x] **Extract MBPP.** Move the existing prompt, generation settings, tool loop and attempt behavior unchanged. Keep [protocol construction](../../src/gradient_gym/evaluation/protocol.py) synchronized with the executed settings. Test malformed calls, invalid test setup, timeout, cancellation and sandbox cleanup.
- [x] **Wire the worker.** Preserve separate model processes, prepared-input verification, candidate digest checks, base tokenizer, progress events, partial files and final publication. Incomplete or duplicate pairs must not produce a successful comparison. Keep training-only, baseline-only, saved evaluation and fresh evaluation paths distinct.
- [x] **Protect provenance.** The fingerprint hashes relative paths and source text throughout `evaluation/`. Expect the refactor to invalidate older baseline reuse. Never bypass the digest. Test matching reuse, changed-code rejection, and offline replay of intact historical scores without rerunning inference.
- [x] **Verify storage and consumers.** Compare reports, paired 95% intervals, child manifests, task-score Parquet and reader verification. Keep existing CLI, API, dashboard and recipe contracts. Keep aggregate-only course reports separate; do not fabricate per-task records.
- [x] **Prove substitutability.** Run a second synthetic evaluator through the same worker adapter. Verify it needs no artifact paths or model-specific coordinator branches. Record remaining MBPP assumptions before considering another production benchmark.
- [x] **Verify and request acceptance.** Run focused offline fixtures, `make check` and `make web`. Record commands, results and limitations. Smoke is not real inference. Obtain separate approval for live model or paid checks. After acceptance, update [architecture](../architecture.md) and add a developer guide under [handbook](../handbook/README.md).

## Deferred decisions

No new benchmark, registry, YAML selector, statistical method, storage backend or UI in this change. When a second real evaluator exists, decide whether both use the same observation schema and whether a lazy registry is warranted. For example, a future `evaluation.evaluator: mbpp` selector must coexist with the current course protocol; it is **not valid configuration today**. Reconsider dedicated evaluation readers or writers only when independent storage, resumability or retrieval requirements outgrow the existing artifact APIs.

**Verification:** `make check` passed (237 tests, lint, formatting, typing and lock). `make web` passed (17 tests, TypeScript and production build). Run `uv run --no-sync pytest -q tests/integration/test_evaluator.py tests/integration/test_analytics.py tests/test_artifacts.py`. The [offline worker fixtures](../../tests/integration/test_evaluator.py) exercise both roles with fake model and sandbox calls. Cancellation retains partial results; missing or duplicate observations do not publish final files. A synthetic evaluator yields one task with a 50-point gain and interval [50, 50] for a deterministic replay check, not a quality claim.

**Provenance:** Moving evaluator sources deliberately changes the harness fingerprint. Matching sealed baselines are reusable; an old fingerprint requires fresh baseline inference. Existing intact reports remain replayable without loading a model. The worker adapter still assumes MBPP test counts, task-based seeds and a shared base tokenizer. The injectable evaluator is a testing boundary, not a new benchmark selector.

**Acceptance:** Review the offline fixture and confirm the baseline migration behavior before adding `docs/handbook/evaluator.md`. No real model, Docker session, Hub access or paid job was used.
