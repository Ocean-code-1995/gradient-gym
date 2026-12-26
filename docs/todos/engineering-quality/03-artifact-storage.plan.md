# Plan 03 (PRs 03a and 03b) — Artifact storage and sparse metrics

**03a merged · 03b awaiting acceptance** · [Checkpoint 1.2.1](README.md) · Two sequential PRs; land a before branching b.

**Depends on:** 01. Land after 02 and preserve its metadata.

## Problem and example

[ExperimentReader](../../../src/gradient_gym/artifacts/reader.py) infers live Arrow columns from the first row, while [Parquet export](../../../src/gradient_gym/artifacts/analytics.py) uses the union. [Storage](../../../src/gradient_gym/artifacts/storage.py) also calls analytics to publish journals, creating a reverse dependency.

```
Rows: {step: 1, loss: 0.2}, {step: 2, loss: 0.1, grad_norm: 0}
Before live: step, loss
After live and sealed: step, loss, grad_norm = [null, 0]
```

## Proposed boundaries

Within `artifacts/`, keep `reader.py` and `writer.py` as lifecycle entry points. Extract `serialization.py` for atomic files and shared Arrow construction, `fingerprints.py` and `redaction.py` for pure helpers, and `events/` for store, journal and publication. Low-level event persistence must not import analytics. Keep SQLite for live events and portable exports for sealed records.

## Phase 2 review · `a407c78`

Reproduced with an in-memory event source: read_metrics returned only step and loss when grad_norm first appeared as zero in row two. Unioning keys alone still leaves empty or all-null columns without stable types. storage.emit also publishes worker events and refreshes the journal every 25 events; writer.finish flushes before export and publishes the manifest last.

**Decision:** Put the journal beside the event store and keep notifications after commit. Use one nullable training-metrics schema, not a global schema for attempts or reports. Track local retention separately from a verified remote reference; the latter is not proof of current availability.

## Phase 3 handoff (combined target)

Consume 02 metadata without recomputing defaults. Define the metrics projection here from analytics.metrics, including nullable grad_norm and the existing gradient_norm spelling for old records. Keep worker events distinct from projected rows: deduplicate remote input by attempt and worker event ID, not step. A single event with loss and eval_loss produces two rows distinguished by stage, each with loss. Test combined and separate events through reconnect and seal. Keep the existing wire validator working; 04 adds receipt semantics, not a second table schema.

**Out of scope:** An experiment index, database migration, rewriting old records or deciding evaluation policy.

## Phase 4 scope

Separate the reproducible reader bug from lifecycle changes. Reverting the event refactor must not lose the metrics fix.

## Delivery checklists

### 03a — Sparse metric fidelity

Branch: `fix/sparse-metrics`

- [x] Keep existing event storage and writer lifecycle. Share only the metric projection and Arrow construction between live reads and new exports.
- [x] Compare live and sealed schemas on empty, all-null, late zero and combined train/validation fixtures. Read an old export unchanged. Manually inspect both series before and after sealing.
- [x] Record offline checks, manual results and limitations separately for this PR. Verify the current client and worker still function without the second PR.

### 03b — Event persistence and publication

Branch: `refactor/artifact-storage`

- [x] Move journal, notifications and lifecycle helpers behind the existing reader/writer API. Preserve the 03a projection and existing SQLite and manifest formats.
- [x] Inject failures around journal refresh, retries and publication; verify 24/25/26 events, deduplication, retention, remote backfill and manifest-last visibility. Inspect a recovered synthetic run.
- [x] Record offline checks, manual results and limitations separately for this PR. Re-run the first PR’s fixtures before closing the plan.

## Combined acceptance reference

The checks below detail the two scopes above, not a third PR.

- Capture sparse, empty, mixed train/validation and same-step histories before moving code. Define stable types for nullable metrics.
- Use one table builder for live reads and final exports. Separate event persistence from post-commit notifications and journal refresh.
- Migrate readers, writers and the remote event bridge. Preserve deduplication, commit-before-broadcast, atomic replacement, terminal publication order, path safety and retention.
- Keep dated schema-v1 paths and checksums stable for existing records. Check remote-only checkpoints are distinguishable from deleted local files.
- Test events 24/25/26, a partial final batch, distinct same-step observations, retry after export failure and a reader crossing the seal boundary. Verify both worker output and local reads.
- **Automated:** Extend `tests/unit/artifacts/test_records.py` and `tests/integration/test_analytics.py` to compare Arrow schemas and values before/after sealing; inject failed writes, retries and duplicate events. Check imports in both directions.
- **Manual:** Use a temporary synthetic run, read metrics before and after closing the writer, then verify its manifest. Expect the late column, null versus zero, and exactly one event per identity.

**03a evidence:** Reproduced three failures on `1404c36`: empty schema, null-only column types and missing late grad_norm. Offline `make check` passed (68 tests, lint, format, types, lock) and `make web` passed (4 tests, TypeScript and build). Existing Transformers and build warnings remain. Simulated Jobs backfill and failed-run sealing passed. No real training, live provider or browser session.

**Manual verification:** In a temporary ExperimentWriter, log training step 1 with loss 0.2, then step 2 with loss 0.1, eval_loss 0.0 and grad_norm 0. Read with ExperimentReader before and after closing. Both tables returned training 0.2, validation 0.0 and training 0.1 in order, with grad_norm [null, 0, 0]. Schema metadata matched and verify returned no errors. Old exports retain their recorded schema; new attempt IDs are text. Human acceptance pending.

**03b evidence:** Started from `5ab09f9`. Reproduced a late append after an interrupted export before the fix. Offline `make check` passed (73 tests including 03a, lint, formatting, mypy and lock check). `make web` passed (4 tests, type checking and production build). Existing Transformers deprecation and frontend build warnings remain. Tests cover refresh at 24/25/26, failed atomic replacement, redaction, duplicate and conflicting events, worker files and stdout, remote backfill, local retention, pinned remote references and visibility during manifest failure.

**Recovery walkthrough:** In temporary storage, write 26 synthetic measurements, interrupt export after the terminal commit and simulate an exited worker. The reader saw running status and 26 events. Two recovery calls returned succeeded; the sealed journal contained the 26 measurements and one terminal event with the original values. Metric tables matched including metadata and verification returned no errors. No live GPU, provider mount or browser session. Human acceptance pending.

**After acceptance:** Document live and sealed reads in `docs/handbook/experiment-artifacts.md`.
