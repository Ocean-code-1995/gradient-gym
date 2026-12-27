# PR 03 — Application and infrastructure documentation

**Awaiting acceptance · Implemented from `f375a63`.** [Roadmap](../README.md#developer-experience--documentation--type-safety) · Depends on [02 · ML domain documentation](02-ml-domain.plan.md) · Next: [04 · Type precision and test quality](04-type-precision-tests.plan.md)

## Problem and example

[ExperimentWriter.log_evaluation](../../../src/gradient_gym/artifacts/writer.py) says “Validate paired observations and publish a child evaluation.” It does not say what enters the method, which identifier comes back, or how the reader uses it. Document the existing signature here; PR 04 owns type changes.

```python
def log_evaluation(self, evaluation: Row) -> str:
    """Publish paired results as a child of the open experiment run.

    Persist attempts and the shared protocol, compute the paired report,
    then seal the evaluation inventory. This method does not run inference.

    Args:
        evaluation: Shared protocol and recorded base and SFT attempts.

    Returns:
        Child evaluation ID to use with the parent run ID when calling
        ExperimentReader.read_task_scores.

    Raises:
        ValueError: If the comparison rejects incompatible or missing pairs.
    """
```

A smaller interface can be shorter:

```python
class JobControl(Protocol):
    """Control provider jobs after the coordinator checks authorization.

    Keep provider-specific requests behind this interface. The coordinator
    owns approval and reconciliation; discovery does not submit jobs.
    """
```

## Implementation checklist

- [x] Inspect [artifacts](../../../src/gradient_gym/artifacts/): explain writer lifecycle, journal ordering, sparse metrics, durable versus derived files, retention, verification and child identities. Distinguish reading a table from verifying it. Do not promise rollback on failed writes.
- [x] Trace [pipeline](../../../src/gradient_gym/pipeline/) responsibilities: preflight, eligibility, preparation adapter, isolated stage dispatch, cancellation, comparison and recovery. Link domain behavior by name rather than copying PR 02 docs.
- [x] Review [configuration](../../../src/gradient_gym/config/) and [schemas](../../../src/gradient_gym/schemas/). Describe effective profiles, units, grouped split constraints, validated receipts, optional fields and meaningful validator failures.
- [x] Cover [execution](../../../src/gradient_gym/execution/), including provider protocols and adapters, artifact transfers, device selection, placement, worker packaging, remote monitoring, approval boundaries and retries. Distinguish hardware probes from estimates and paid operations. Never include credentials or personal paths.
- [x] Review [CLI](../../../src/gradient_gym/cli/) and [API](../../../src/gradient_gym/api/) entry points, including nested routes. Document session checks, user-visible errors, event cursors and disconnect behavior. Check whether FastAPI exposes docstrings as route descriptions.
- [x] Inventory remaining package markers, reporting, tracking and CI helpers. Document active responsibilities only; do not describe future algorithms as shipped. Keep scripts, generated files and standalone skill tools within their actual ownership.
- [x] Run `make check` and `uv run --no-sync gradient-gym --help`. Check existing worker archive, receipt, eligibility, local worker and artifact tests. Compare API paths, status codes, payload schemas and CLI flags before/after. Review intentional description-only changes separately.

**Manual acceptance:** Trace one synthetic run from CLI/API request to a sealed child and reader lookup. Explain which step can submit paid work and which only monitors. Verify documentation against fake provider tests; do not launch a job.

**Compatibility:** Keep route descriptions public and concise. Only OpenAPI descriptions changed. Source text affects worker bundle identity: review outstanding quotes again before submission. Historical receipts and archives remain untouched.

## Handoff

Verified through `1b41aea` against `f375a63`:

- `make check`: lint, formatting, mypy, 237 tests and offline lock check passed. Four Transformers deprecation warnings. `make web`: 17 tests, type check and build passed with a bundle-size warning.
- `uv run --no-sync gradient-gym --help` passed. All 18 captured parser help texts matched. OpenAPI comparison found 25 description edits only. All 37 edited Python syntax trees matched after excluding docstrings. In-scope Ruff docstring checks passed.
- Offline `gradient-gym run configs/experiments/mbpp-sft.yaml --profile smoke` in temporary storage: local dispatch produced a sealed evaluation. `ExperimentReader.verify` reported no errors and `read_task_scores` returned three rows using the run ID as the evaluation ID.
- 134 targeted offline tests covered artifacts, receipts, eligibility, workers, packaging, analytics and fake Jobs providers. Review estimates cost; approved submission can start paid work. Monitoring follows an existing job without resubmitting. No live provider or GPU run.
- Empty tracking and selection package markers and existing CI helpers needed no edits. Type changes remain in PR 04.

After explicit acceptance, add the application documentation section to `docs/handbook/developer-experience.md` and link it from the [handbook index](../../handbook/README.md).
