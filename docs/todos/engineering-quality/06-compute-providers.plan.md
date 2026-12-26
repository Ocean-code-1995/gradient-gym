# Plan 06 (PRs 06a and 06b) — Compute provider boundaries

**Draft** · [Checkpoint 1.2.1](README.md) · Two sequential PRs; land a before branching b.

**Depends on:** 04 supplies contracts; 05 owns orchestration. Complete before Runpod.

## Problem and example

The [provider package](../../../src/gradient_gym/execution/providers/__init__.py) aggregates catalogs, but [quotes](../../../src/gradient_gym/pipeline/quotes.py), [monitoring](../../../src/gradient_gym/pipeline/remote.py), [receipt import](../../../src/gradient_gym/pipeline/remote_results.py) and [deployment](../../../src/gradient_gym/execution/deployment.py) still know Hugging Face SDK details.

```
Before: job = api.inspect_job(namespace=account, job_id=job_id)
After:  status = job_control.status(reference)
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

- [ ] Keep existing provider calls. Harden approval replay checks, durable staging, dispatch ambiguity, receipt grace and cancellation under the monitor lock. Reuse existing state labels when sufficient.
- [ ] Crash on both sides of dispatch. Test identical retries, changed payload with old approval, expired staging, account mismatch and ambiguous matches. Manually reconnect and cancel in the fake service; observe at most one dispatch and no false success.
- [ ] Record offline checks, manual results and limitations separately for this PR. Verify the current client and worker still function without the second PR.

### 06b — Provider adapters and worker packaging

Branch: `refactor/compute-providers`

- [ ] Extract catalog, lifecycle and transfer adapters around proven behavior. Keep Hub operations and bootstrap separate. Preserve reviewed bundle identity across review and submission for unchanged bytes.
- [ ] Run 06a against the extracted adapter, a second fake and a partial catalog failure. Import from the isolated tracked archive. Inspect a quote without allocating hardware and verify separate evaluation approval.
- [ ] Record offline checks, manual results and limitations separately for this PR. Re-run the first PR’s fixtures before closing the plan.

## Combined acceptance reference

The checks below detail the two scopes above, not a third PR.

- Map each SDK call and assign its owner. Keep bundles and normalized records independent of HF volume types; preserve deterministic reviewed bytes.
- Move provider operations behind typed interfaces. Keep budget, confirmation, request identity and retry policy in the coordinator; preserve per-provider billing units and cleanup semantics.
- Separate status polling, journal ingestion and result verification. Preserve uncertain submission, account binding, cancellation races, private uploads and receipt grace periods.
- Exercise a second fake provider with different status and pricing conventions. Reject unsupported operations rather than silently falling back.
- Inject crashes before and after marking dispatch, after acceptance before saving the ID, and during cleanup. Test zero, multiple and wrong-account matches, expiry and delayed receipts. Verify evaluation stays tokenless where required.
- **Automated:** Run `tests/integration/test_jobs.py` and `test_hf_worker.py` plus shared fake-provider contract tests. Prove refresh never allocates, changed offers require reapproval, reconnect never resubmits and terminal status alone cannot certify artifacts.
- **Manual:** With fake adapters, fail one catalog, inspect the remaining offer, simulate lost submission response, then reconnect and cancel. Expect one job, an explicit pending state and confirmed release before reporting termination.

**06a evidence:** Not run. Human acceptance pending.

**06b evidence:** Not run. Human acceptance pending.

**After acceptance:** After separate live acceptance, document the verified provider lifecycle in `docs/handbook/huggingface-jobs.md`; keep unverified steps labelled.
