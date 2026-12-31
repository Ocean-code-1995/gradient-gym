# 1.2.16 · PR 01 — Recover Standard evaluations without regenerating answers

**Awaiting acceptance · implemented offline · first of three.** [Roadmap](../README.md#checkpoint-1216--experiment-reliability) · [Architecture](../../architecture.md#experiment-reliability)

## Problem and outcome

Before: an L4 generated 1,542 answers, then local scoring failed before its first progress event. Recovery required a private receipt download and a manually linked scoring run. The generic RuntimeError does not prove why Docker failed. Today `stage_remote` writes scratch and `execute_benchmark` unlinks it before `finalize`. A green review is not a guarantee that Docker will still be available later.

After: “Generation complete · scoring blocked” explains what to fix. Recheck the pinned sandbox and retry only scoring, even after restarting the dashboard. No second generation, paid approval or new bucket. Scope: Standard single-turn MBPP (local and HF Jobs); exclude course evaluation, retraining and general job retries.

## Run detail wireframe (illustrative)

```text
Generation ✓ 1,542 / 1,542    L4 released      Scoring blocked
Local Docker engine unavailable · last check 09:42
Start Docker on this machine.                       [Recheck]
Private answers verified · recovery available until 02 Jan 09:42 UTC
[Retry scoring locally]  [Discard recovery data…]   [Details ▸]
No GPU job. Restarts scoring from answer 1. Original record preserved.

After retry → Scoring locally · 320 / 1,542      [Open attempt]
After success → Results ready                  [View comparison]
```

Disable retry until ready; announce state changes, not every progress tick. Show missing CLI, daemon, image, changed digest, unavailable receipt and sandbox failure separately. Offer the correct setup command for a missing image; never silently pull, substitute a tag or run generated code on the host.

## Proposed files and ownership

```text
src/gradient_gym/
  evaluation/sandbox.py                readiness and isolated smoke check
  artifacts/scoring_receipts.py        private cache, atomic index and expiry
  pipeline/benchmark_run.py            local and remote handoff
  pipeline/scoring_recovery.py         eligibility, claim, replay and cleanup
  pipeline/remote{,_results}.py        sync ownership and transfer verification
  api/jobs.py · cli/jobs.py            adapters only
dashboard/src/features/
  evaluation/workspace/{Review,ScoringRecovery}.tsx
  runs/RunDetail.tsx
tests/                                  synthetic receipt and recovery fixtures
```

## Contract and implementation checklist

```text
review → generation → verify + persist → recheck sandbox → score → seal → purge
                              ↑                 ↓ blocked / interrupted
                        same receipt ← explicit local retry → linked attempt
```

- [ ] Share one typed readiness result across review, scoring and retry. Check Docker engine, exact image ID and a harmless isolated execution using the existing networkless, unprivileged limits. Repeat just before scoring. Keep provider completion distinct from scoring and cleanup status.
- [ ] Validate the checksum, recorded digest, original request ID, design, pinned model revisions, task and prompt hashes, generation schedule, count, size, software, image and any reused reference evidence. For local generation persist the same envelope before scoring. Reject mismatches; never accept user paths or arbitrary bucket names.
- [ ] Atomically persist verified bytes and metadata under a root-scoped private recovery directory outside run inventories (owner-only, no symlinks, no raw text in logs, exports or API). Show temporary retention at review. Proposed failed-attempt TTL: 24 hours from verification, not extended by retries. Protect active scoring; sweep expired entries at startup and on access. Expiry blocks reads even before deletion. Make discard explicit and confirmed.
- [ ] Distinguish local cache from provider storage. Only remove owned staging after a durable handoff under the existing ownership rules; report pending/failed cleanup separately. For a historical failed run without cache, allow an explicit restore only from a still-accessible verified receipt with recorded identity and digest. No implied recovery after deletion or expiry.
- [ ] Expose root-scoped recovery status, recheck and idempotent retry through pipeline, CLI and authenticated API. Lock per source receipt across sync, tabs and processes; reconcile crashed owners. Create a new scoring attempt referencing the failed evaluation and training candidate, preserving original receipt identity. Never rewrite sealed runs. On repeat return the active or successful attempt. No start/submit call.
- [ ] Restart scoring from zero via existing validation, paired scoring and sealing. Publish only complete evidence, deduplicate history and link both directions via the derived index. Keep failed replays recoverable within TTL. Delete temporary answers after verified publication, independent of PR 03's explicit inspection policy.
- [ ] Wire the panel into review, failed run detail and history. Keep normal success, local generation, reference reuse and old runs without receipts readable.

## Verification and manual acceptance

Local verification: make check (319 tests), make web (75 tests and build). Synthetic remote failure, single replay, cache integrity, expiry and explicit UI gating passed. Manual acceptance remains open; no provider, real model or paid run used. Checklists remain the acceptance criteria.

- [ ] Offline: fake Docker and Hub; cover outage after review, changed image, corrupt/truncated receipt, cross-root and symlink rejection, interrupted transfer, simultaneous retries, cancellation, restart, expiry, discard, cleanup failure and success. Assert zero provider submissions on recovery, exactly one published result, identical scores to clean scoring and no answer leakage. Run `make check` and `make web`.
- [ ] Manual: use synthetic completed generation; simulate missing engine, reload, restore readiness, double-click retry. Expect one linked result with original comparison charts. Reopen source and confirm cleanup. Repeat with an invalid digest: no retry. Keyboard-test controls and narrow layout.

**Decision:** 24-hour private recovery window; link retries to the exact generation and training source without changing sealed records. After acceptance extend [MBPP how-to](../../handbook/mbpp-sft.md) with local recovery, retention and deletion. No paid validation required.
