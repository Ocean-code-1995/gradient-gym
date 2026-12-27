# Plan 06 (PRs 06a and 06b) — Compute provider boundaries

**06a merged · 06b awaiting acceptance** · [Checkpoint 1.2.1](README.md) · Two sequential PRs; land a before branching b.

**Depends on:** 04 supplies contracts; 05 owns orchestration. Complete before Runpod.

## Problem and example

The [provider package](../../../src/gradient_gym/execution/providers/__init__.py) aggregates catalogs, but [quotes](../../../src/gradient_gym/pipeline/quotes.py), [monitoring](../../../src/gradient_gym/pipeline/remote.py), [receipt import](../../../src/gradient_gym/pipeline/remote_results.py) and [deployment](../../../src/gradient_gym/execution/deployment.py) still know Hugging Face SDK details.

```
Before: job = api.inspect_job(namespace=account, job_id=job_id)
After:  status = job_control.status(account, job_id)
        coordinator.reconcile(status)  # no automatic resubmission
```

## Proposed boundaries

Under `execution/providers/` introduce narrow protocols for catalog, lifecycle and artifact transfer. Move HF-specific SDK calls, labels, volume mapping and status normalization into a `huggingface/` adapter. Separate Hub model/dataset access from the machine provider. Keep the course score parser in evaluation, not job control. Preserve [Jobs safeguards](../huggingface-jobs.plan.md) and the [Runpod boundary](../runpod.plan.md).

## Phase 2 review · `a407c78`

pipeline/remote.py records staging before dispatch and an uncertain state around submission. A restart with no job ID can enter reconciliation even when dispatch was never attempted. Existing Jobs tests cover a lost response, cancellation races and receipt grace; they do not establish recovery at every persistence boundary.

**Decision:** Persist an attempt marker before the external call. Clean up interrupted pre-dispatch staging explicitly. For an uncertain attempt, reconcile only a unique owned match; never resubmit automatically. Require quote expiry, bounded runtime, account binding, cancellation and observable release for paid adapters. A terminal job is not a verified result. Catalog-only adapters need none of the paid controls.

Keep execution/launch.py usable with the standard library before dependency installation. Worker model upload and MBPP Hub reads are not compute control. deployment.bundle uses tracked files, so check new adapter modules in the archive.

## Phase 3 handoff (combined target)

Own the remote coordinator in pipeline/remote.py and its provider calls in adapters. Preserve the existing approval digest over root and reviewed plan including pinned inputs, profile, stage, source, account, price, timeout and bundle. Recompute on new submission and check expiry after staging. A repeated identical request returns its existing run, never a new dispatch. Reject changed payloads even when an old key and approval are replayed.

Under the monitor lock, distinguish durable staging (no dispatch marker: fail safely and report owned temporary resources) from submission uncertain (marker saved: reconcile only). Missing or unreadable state is not proof of no dispatch. Preserve pending cancellation across restarts. Confirm release separately from receipt validity; use 04 validation before success. Never delete a user repository. Keep the existing API usable by the pre-07 UI and include the isolated archive import test now.

**Out of scope:** Runpod integration, paid validation, public uploads, automatic provider failover or new model hosting.

## Phase 4 scope

Prove recovery against the current HF client before replacing SDK call sites. Avoid changing the crash protocol while extracting adapters.

## Delivery checklists

### 06a — Paid dispatch and recovery

Branch: `fix/job-recovery`

- [x] Keep existing provider calls. Harden approval replay checks, durable staging, dispatch ambiguity, receipt grace and cancellation under the monitor lock. Reuse existing state labels when sufficient.
- [x] Crash on both sides of dispatch. Test identical retries, changed payload with old approval, expired staging, account mismatch and ambiguous matches. Manually reconnect and cancel in the fake service; observe at most one dispatch and no false success.
- [x] Record offline checks, manual results and limitations separately for this PR. Verify the current client and worker still function without the second PR.

### 06b — Provider adapters and worker packaging

Branch: `refactor/compute-providers`

- [x] Extract catalog, lifecycle and transfer adapters around proven behavior. Keep Hub operations and bootstrap separate. Preserve reviewed bundle identity across review and submission for unchanged bytes.
- [x] Run 06a against the extracted adapter, a second fake and a partial catalog failure. Import from the isolated tracked archive. Inspect a quote without allocating hardware and verify separate evaluation approval.
- [x] Record offline checks, manual results and limitations separately for this PR. Re-run the first PR’s fixtures before closing the plan.

## Combined acceptance reference

The checks below detail the two scopes above, not a third PR.

- Map each SDK call and assign its owner. Keep bundles and normalized records independent of HF volume types; preserve deterministic reviewed bytes.
- Move provider operations behind typed interfaces. Keep budget, confirmation, request identity and retry policy in the coordinator; preserve per-provider billing units and cleanup semantics.
- Separate status polling, journal ingestion and result verification. Preserve uncertain submission, account binding, cancellation races, private uploads and receipt grace periods.
- Exercise a second fake provider with different status and pricing conventions. Reject unsupported operations rather than silently falling back.
- Inject crashes before and after marking dispatch, after acceptance before saving the ID, and during cleanup. Test zero, multiple and wrong-account matches, expiry and delayed receipts. Verify evaluation stays tokenless where required.
- **Automated:** Run `tests/integration/test_jobs.py` and `test_hf_worker.py` plus shared fake-provider contract tests. Prove refresh never allocates, changed offers require reapproval, reconnect never resubmits and terminal status alone cannot certify artifacts.
- **Manual:** With fake adapters, fail one catalog, inspect the remaining offer, simulate lost submission response, then reconnect and cancel. Expect one job, an explicit pending state and confirmed release before reporting termination.

**06a evidence:** Approved and implemented from `1b752a1`. [Submission](../../../src/gradient_gym/pipeline/remote_submission.py) binds the original request and output root to approval before resolving retries. The coordinator flushes staging, dispatch intent and accepted ID under the monitor lock. An identical retry returns the existing key. A changed payload or an older record without a request fingerprint cannot authorize a retry. Sync never launches a job.

Interrupted staging: only an explicit pre-dispatch marker permits cleanup. Verify account, private bucket ID and random ownership description before removing the temporary bucket. Unverified cleanup is reported for manual inspection. No model repositories or post-dispatch buckets are removed. Missing or unreadable state needs inspection. After the marker, even zero matches mean uncertainty, not permission to retry. Cancellation stays pending until a terminal observation; an unacknowledged cancellation may be sent again on sync. Completion still requires validated artifacts within the existing receipt workflow.

Offline `make check` passed (167 tests, lint, formatting, types, lock), including [crash recovery](../../../tests/integration/test_job_recovery.py), existing Jobs and worker packaging tests. `make web` passed (5 tests, TypeScript, production build). Manual fake-service check: break one catalog, review the remaining A100 probe, lose the launch response, replay the request and reconnect with cancellation. Observed one dispatch, one cancellation, pending with release false, then confirmed release and a cancelled manifest. No live Hub access, GPU allocation, paid job or real bucket deletion. Live storage permissions, provider timing and outage behavior remain unverified. Merged in #14.

**06b evidence:** The [provider contracts](../../../src/gradient_gym/execution/providers/contracts.py) separate read-only discovery from paid operations. The coordinator still owns budget, approval, attempt identity, recovery and receipt verification. A changed billing increment invalidates the quote. Only the existing Hugging Face preset can dispatch.

| Owner | Operations |
| --- | --- |
| HF catalog | Hardware listing, account and credit discovery, price/stock normalization |
| HF jobs | Identity, label search, inspection, submission, mounts, timeout, logs and cancellation |
| HF buckets | Private staging, ownership-checked cleanup, receipt and journal downloads |
| Hub | Model and dataset revisions, access checks, file metadata and checkpoint downloads |
| Worker and evaluation | Worker uploads with a distinct training token. Evaluation mounts pinned inputs without an upload token. Course parsing lives in [evaluation](../../../src/gradient_gym/evaluation/course.py). |

Offline `make check` passed (173 tests including all 06a fixtures, lint, formatting, types and lock). [Provider tests](../../../tests/integration/test_provider_contracts.py) cover a second lifecycle and discovery implementation, stale offers, billing increments and partial outages. The [archive test](../../../tests/integration/test_worker_archive.py) checks repeatable bytes, a standard-library launcher and imports from extracted sources using installed dependencies. `make web` passed (5 tests, TypeScript and production build).

Manual offline check: one catalog failed, the A100 probe remained reviewable without allocation, and a lost response followed by replay and cancellation produced one dispatch and one cancellation. Release remained false until the provider confirmed cancellation. No live Hub access or paid job. Fresh container installation, actual pricing, GPU execution and remote storage remain unverified. Human acceptance pending.

**After acceptance:** After separate live acceptance, document the verified provider lifecycle in `docs/handbook/huggingface-jobs.md`; keep unverified steps labelled.
