# PR 02 — ML domain documentation

**Draft · Direction agreed; implementation pending approval.** [Roadmap](../README.md#developer-experience--documentation--type-safety) · Depends on [01 · Documentation and typing standards](01-standards.plan.md) · Next: [03 · Application and infrastructure documentation](03-application-infrastructure.plan.md)

## Problem and ownership

“Encode approved rows and join original validation questions by task ID” omits the source lifetime and the teacher-solution boundary. Explain the handoffs below. This is a documentation pass, not a new workflow.

```text
Experiment configuration → DataPipeline → PreparedDataset
                                ├─ verified tasks + tools → Evaluator (base)
                                └─ training inputs → TrainingMethod → saved candidate
                                                    └─ Evaluator (candidate)
Base + candidate observations → paired comparison → experiment storage
```

The worker records progress throughout. Training-only runs skip comparison. Do not imply evaluation depends on SFT labels or the official course benchmark.

## Proposed examples

### Class and constructor

```python
class DataPipeline:
    """Coordinate reproducible dataset preparation for an experiment.

    Supports staged inspection and automated preparation without requiring
    an experiment directory. Loading a new source invalidates previously
    validated reports and split assignments.

    Args:
        recipe: Experiment configuration. Resolve revisions on a private
            copy without changing the caller's recipe.
        profile: Effective settings controlling dataset limits.
        reviewed_groups: Expected task count from a reviewed remote plan.
    """
```

### Public method and private helpers

```python
def prepare(
    self,
    splits: DatasetSplits,
    preprocessor: SFTPreprocessor | None = None,
) -> PreparedDataset:
    """Transform validated splits into training and evaluation inputs.

    Training examples retain conversations and supervised token labels.
    Evaluation uses original benchmark questions and tests without
    exposing teacher solutions.

    Args:
        splits: Validated assignments produced by this pipeline.
        preprocessor: SFT transformation strategy. If omitted, use the
            tokenizer pinned by the resolved recipe.

    Returns:
        Training examples, evaluation tasks, fingerprints and diagnostics.

    Raises:
        ValueError: If inputs are stale or incompatible, or supervision
            targets are invalid.
    """

def _check_source(self, source: ResolvedSource) -> None:
    """Reject sources modified or replaced since the last load."""

def _configure_sft(
    self, context: RunContext, *, has_validation: bool
) -> SFTConfig:
    """Translate resolved training settings into native TRL configuration.

    Keep configuration independent of model allocation so it can be
    tested without accelerator hardware.
    """
```

### Interface versus implementation

```python
class Evaluator(Protocol):
    """Define execution for one benchmark and one model.

    Preserve task and attempt identity for checkpoint comparisons.
    The worker owns progress and storage; comparison consumes saved scores.
    """

    def evaluate(self, context: EvaluationContext) -> Iterator[Observation]:
        """Execute the benchmark against the supplied runtime.

        Args:
            context: Model, verified tasks, tools, settings and cancellation hook.

        Yields:
            One observation per completed task attempt.

        Raises:
            InterruptedError: If evaluation is cancelled.
        """
        ...

class MBPPEvaluator:
    """Evaluate Python tool calling on MBPP development tasks.

    Each attempt uses a fresh isolated Python session. The model receives
    the original question and one example test, then uses structured
    tool calls to develop its solution.

    Scores include every test, including the example shown in the prompt.
    This is local development evaluation, not the official course job.
    """
```

### Numerical contract

```python
def compare(
    rows: list[Row], protocol: Row, draws_count: int = DEFAULT_DRAWS
) -> Row:
    """Estimate the paired performance difference between two checkpoints.

    Average repetitions within each task before resampling task IDs with
    replacement. Both checkpoints share the sampled IDs in every draw.

        gain_pp = 100 * mean(sft_score - base_score)

    The 95% percentile interval describes task-sampling uncertainty
    conditional on these checkpoints, not variation across training seeds.

    Args:
        rows: Recorded observations for both model roles.
        protocol: Shared evaluation design and benchmark identity.
        draws_count: Number of paired bootstrap resamples (5,000 or 10,000).

    Returns:
        Aggregate scores, gain and interval in percentage points,
        per-task differences and comparison verdict.

    Raises:
        ValueError: If attempts are incomplete, duplicated or incompatible,
            or the draw count is unsupported.
    """
```

## Implementation checklist

- [ ] Review [data](../../../src/gradient_gym/data/), [models](../../../src/gradient_gym/models/), [training](../../../src/gradient_gym/training/), [losses](../../../src/gradient_gym/losses/) and [evaluation](../../../src/gradient_gym/evaluation/). Explain ownership, selection limits, grouped splits, fingerprints, pinned revisions and verified handoffs.
- [ ] Document assistant-only labels, ignored targets, truncation, native parity, placement, checkpoint output and failure modes. Distinguish supported full SFT from future methods.
- [ ] Describe cancellation, partial observations, seed identity, failure denominators, baseline reuse and aggregate-only course reports. Distinguish required identity from incidental iteration order.
- [ ] Review numerical routines against [paired scoring](../../../src/gradient_gym/evaluation/comparison/paired.py) and [statistical rationale](../../statistical-evaluation.md). Include definitions, shapes, units, assumptions, edge cases, limitations and references where relevant. Quick remains diagnostic.
- [ ] Keep prompts, chat templates, tool descriptions, defaults, output schemas and math unchanged. Group evaluation edits together: [evaluator_digest](../../../src/gradient_gym/evaluation/protocol.py) hashes source text and paths, including docstrings. Document fresh baseline inference for new comparisons; never weaken the digest or rewrite old results.
- [ ] Run `uv run --no-sync pytest -q tests/integration/test_data_pipeline.py tests/integration/test_evaluator.py tests/integration/test_analytics.py tests/unit/training` and `make check`. Confirm historical replay and changed-code rejection.

**Manual acceptance:** Follow one validation task from loading to scoring using docstrings alone. Explain why a gain of 0.25 is 25 percentage points, not a claim about independent training runs.

**Open decision:** Which formulas need a primary citation beyond the existing statistical notes? Add only references that match the actual implementation.

## Handoff

Record the verified revision, commands, results, exceptions and limitations here before requesting acceptance. No implementation checks have run for this plan yet. After explicit acceptance, add the ML documentation section to `docs/handbook/developer-experience.md` and link it from the [handbook index](../../handbook/README.md).
