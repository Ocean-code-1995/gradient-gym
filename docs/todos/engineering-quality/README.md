# Checkpoint 1.2.1 — Engineering quality

**Phase 5 · 01–08 merged · 09 awaiting acceptance.** PR numbers here are proposed work items, not GitHub issue or PR numbers.

[Roadmap](../README.md) · [Architecture](../../architecture.md) · [Training methods](../training-methods.plan.md) · [Next: Data pipeline](../data-pipeline-refactoring.plan.md) · [Then: Evaluator](../evaluator-refactoring.plan.md) · [Later: Runpod](../runpod.plan.md)

The goal is to make experiments easier to trust and the code easier to extend without changing how users launch a run. Keep one Python application, an optional dashboard and portable experiment files. The audit baseline is merged main `a407c78`. Reviewed on `3ffed17` (same source tree). Each plan records its findings and proposed tests. See each checklist for verification and outstanding human acceptance.

## Five phases

1. **Draft the plans.** Capture the problem, example, proposed ownership, exclusions, risks, tests and acceptance steps for each change. This directory is the output.
2. **Review each plan against the code.** Start with 01. Trace its callers, persisted data, tests and failure paths. Challenge the proposed split: what breaks, what can stay, and what test would detect a regression? Amend the file and record the reviewed revision, findings and open decisions. Finish all nine reviews before implementation.
3. **Review the plans together.** Walk one local Quick run and one simulated remote run from configuration through recovery and reporting. Resolve the handoffs below. Give each shared rule one owner, identify migration order, and ensure no intermediate PR requires code from a later one.
4. **Assess readiness.** Publish a short go/no-go assessment here. Reconcile every audit finding with a test or reason for deferral. Confirm scope, remaining risks, PR size and order. Split or combine work if that improves reviewability. Obtain explicit approval of the revised plans before changing code.
5. **Implement one PR at a time.** Branch from updated main, make focused conventional commits, run relevant offline checks and review the diff. With authorization, push, open against main, wait for green CI and merge before the next branch. Record verification separately from human acceptance. Only convert accepted behavior into [handbook guides](../../handbook/README.md).

## Phase 4 — Readiness decision

**Approved for sequential offline implementation.** 04a covers Quick split preflight only. Keep nine design plans and deliver them in **14 PRs**. The split criterion is independent verification and rollback, not file length. The first change in each pair fixes a specific behavior; the second preserves that fix while moving responsibilities. Do not combine pairs across ownership boundaries.

**Branch policy:** Branch from freshly fetched main for each PR. PR 01 starts at `a407c78` with the outstanding plans committed separately. Reassess affected paths if the base moves.

**Per-PR gate:** Reproduce the targeted failure before a fix, or freeze existing behavior before a refactor. Run the scoped fixtures and existing checks on the resulting head, including dashboard checks for wire changes. Each intermediate revision must work with its own client, worker and persisted records. Stop on an unreadable record, ambiguous charge, missing test evidence or a dependency on a later PR. Do not roll back by rewriting records or redispatching jobs.

### Approved decisions

- **04a:** Reject paid Quick training when group evidence for the pinned revision is missing or insufficient. Explain how to retry verification; no silent fallback to 385. A read-only preflight may add latency. It does not guarantee successful tokenization or training.
- **05a:** Require successful, sealed local sources with verified prepared inputs. A prepare-only run can retain its inputs even when normal retention is disabled. A deleted candidate prevents evaluation, not training from intact prepared data. Failed or interrupted runs remain inspectable but cannot seed new actions. Remote course evaluation uses its own verified revision, not local retention.
- **08:** Keep Python 3.13 as the existing CI baseline. Add clean lower-version probes before requiring them. No change to declared support, branch protection or coverage thresholds.

### Baseline, not implementation acceptance

- Existing Python 3.13 environment: `HF_HUB_OFFLINE=1 UV_OFFLINE=1 .venv/bin/python -B -m pytest -q -p no:cacheprovider` — 57 passed, 3 warnings.
- Existing dashboard dependencies, Node 25.9.0: `npm test -- --no-cache` — 4 passed; `./node_modules/.bin/tsc --noEmit` passed. No fresh install, production build, Node 22 CI run or browser acceptance in this assessment.
- `uv sync --locked --offline --dry-run --all-extras --python VERSION` resolved for 3.11, 3.12 and 3.13. The first two would require 12 and 5 downloads respectively on this machine. This is not proof of installation or Linux compatibility. No real training, live provider or full CI run.

## Proposed PR sequence

| Plan | Delivery scope |
| --- | --- |
| [01 · Engineering standards](01-engineering-standards.plan.md) | Agree on module ownership, naming and review triggers without arbitrary size limits. |
| [02 · Evaluation integrity](02-evaluation-integrity.plan.md) | Separate shown examples from scoring policy, centralize seeds and record only known provenance. |
| [03 · Artifact storage and sparse metrics](03-artifact-storage.plan.md) | **03a** Sparse metric fidelity → **03b** Event persistence and publication |
| [04 · Typed contracts and shared policies](04-typed-contracts.plan.md) | **04a** Quick split preflight → **04b** Effective profiles and receipts |
| [05 · Experiment orchestration](05-experiment-orchestration.plan.md) | **05a** Saved-run eligibility → **05b** Worker and evaluation orchestration |
| [06 · Compute provider boundaries](06-compute-providers.plan.md) | **06a** Paid dispatch and recovery → **06b** Provider adapters and worker packaging |
| [07 · Dashboard architecture](07-dashboard-architecture.plan.md) | **07a** Recipe setup and approval → **07b** Monitoring and results |
| [08 · Architecture enforcement and CI](08-architecture-enforcement.plan.md) | Protect the boundaries with dependency tests, parity checks, version coverage and CI reporting. |
| [09 · Repository cleanup and documentation](09-repository-cleanup.plan.md) | Retire unused placeholders and compatibility paths, then reconcile docs with shipped behavior. |

`01 → 02 → 03a → 03b → 04a → 04b → 05a → 05b → 06a → 06b → 07a → 07b → 08 → 09`

02 updates evaluation producers and the existing serializer together. 03 moves storage only after that behavior is covered. Every PR includes its own regression tests; 08 enforces the shared rules, not the first round of testing. Each sub-plan owns its checklist.

## Phase 2 findings

Targeted offline probes reproduced dropped late metrics (03), a Quick split accepted by preliminary checks but rejected at partitioning (04), and dashboard rejection of all three bundled recipes accepted by Python (07). The pinned course evaluator confirms all-tests scoring (02). The remaining findings are code and test review, not live execution evidence. No full CI matrix or paid jobs were run.

## Phase 3 — Cross-plan architecture review

These are design decisions for the drafts, not shipped guarantees. Each Phase 3 handoff defines the combined target; Phase 4 delivery checklists govern individual PRs. The flow numbers below indicate responsibility, not merge order.

### Local Quick walkthrough

1. **Configure (07 → 05 → 04).** CLI and dashboard use Python defaults and the same operation checks. Parsing a recipe is not proof that a run is feasible. For 385 distinct tasks and a 90/10 split, reserve 39 validation tasks, then select 16 train and 8 validation groups from their respective pools. Reject 99/1 because it yields only four validation groups.
2. **Prepare and compare (05 → 02).** Verify prepared files and pin the protocol. Run the base model first, then SFT for ten updates, validating at 2, 4, 6, 8 and 10. Verify the candidate digest before inference. Compare one attempt per role for each of the same eight tasks. Score all tests, including the shown example. Label this a development check, not certificate evidence.
3. **Monitor and recover (03 → 07).** Store events before broadcasting. A reconnect must restore ten training and five validation loss observations, not necessarily fifteen events. Reopening a sealed run must yield the same values. Resume starts new training from prepared data; evaluate uses retained weights; fresh recomputes the baseline. Never infer optimizer recovery.
4. **Report (02 → 03).** Seal child evaluation artifacts separately from the parent. Preserve known analysis settings, omit unknown settings and leave historical reports intact. A failed comparison cannot create a successful evaluation. A development run with no holdout trains only.

### Simulated Hugging Face walkthrough

1. **Review (04 → 06 → 07).** Pin data and verify group counts for Quick training, resolve the profile and build the bundle before approval. Show price, exposure and expiry. Changed inputs require new approval; a catalog refresh cannot allocate compute.
2. **Dispatch (06).** Persist intent, stage privately and recheck expiry. Record uncertainty before the external call. After interruption, distinguish known pre-dispatch failure from a possible paid attempt. Recover by the original key and account; ambiguous matches require intervention. Never submit on reconnect.
3. **Recover (06 → 04 → 03).** Reconcile cancellation and provider release independently of success. Backfill gaps and verify receipt identity, performance, measurements and candidate files. A completed provider job with a delayed receipt remains unverified during the grace period. Corrupt evidence cannot produce success.
4. **Evaluate (06 → 02 → 03 → 07).** Require a separate approval for the exact private training revision. The local prepared-file rule does not apply to this remote action. Import the pinned course report with its own provenance; do not manufacture local attempts or silently combine benchmarks.

### Migration boundaries

| Owner | What must land together |
| --- | --- |
| 01 → 08 | Document legal dependency edges first; enforce narrow runtime rules later. |
| 02 → 03 | Introduce protocol identity and optional analysis metadata in place, then preserve them through storage extraction. |
| 03 → 04 | Storage owns sparse row projection. Receipt validation owns required wire observations; never count projected rows as incoming events. |
| 04 → 05/06 | Ship resolver, split feasibility, current quote integration and worker/reader agreement before extracting orchestration. |
| 05 → 07 | Supply eligibility and rejection reasons additively. Update any strict client schema in the same PR; UI restructuring can wait. |
| 06 → 07 | Keep approval and recovery authoritative on the server. Preserve wire compatibility or update the existing client atomically. |
| 06/07 → 08 → 09 | Add bundle and UI tests with the behavior, run them in CI, then retire the hardware shim and forbid obsolete imports together. |

### Verification and limits (pre-implementation review)

On the reviewed tree, 35 existing offline tests passed using `.venv/bin/python -B -m pytest -q -p no:cacheprovider tests/test_loop.py tests/integration/test_jobs.py tests/integration/test_analytics.py tests/integration/test_hf_worker.py`. The sandboxed run aborted importing PyTorch; the same selection passed outside the sandbox. These cover separate local components, fake Jobs, worker and report paths, not an end-to-end real Quick run or the proposed new regression cases. No paid compute, browser run or full CI matrix.

## Audit traceability

The linked plans above record each delivery. The final offline suite covers the implemented rows below. See [09 verification](09-repository-cleanup.plan.md#implementation-and-acceptance) for clean checkout results and [08](08-architecture-enforcement.plan.md) for hosted CI. Import rules cover explicit imports, not dynamic resolution. Fake providers cannot establish CUDA, billing or course compatibility.

| Finding | Owner | Verification or deferral |
| --- | --- | --- |
| Mixed responsibilities and inconsistent names | 01, 09 | Canonical imports, negative boundary tests and clean source scan |
| All-tests scoring needs an explicit label | 02 | Scoring regression preserves 1/3 for a shown-only pass; no hidden-only change |
| Seed formula repeated; imported reports inherit local metadata | 02 | Seed fixtures, old replay, no invented bootstrap settings |
| Live Arrow reads omit later columns | 03a | Live/sealed schema and value equality including null and zero |
| Storage imports analytics; writer mixes lifecycle and export | 03b | Import checks, interrupted publication, retry and manifest verification |
| Generic dictionaries and scattered Quick settings | 04a/b | Preflight 99/1 rejection, non-null metrics and shared cadence |
| Large experiment runner, CLI and API; inconsistent source checks | 05a/b | Matching decisions before allocation and workflow failure tests |
| Training and evaluation depend on orchestration | 05b, 08 | No upward runtime imports or heavyweight configuration side effects |
| HF-specific calls in generic workflows | 06a/b | Two fake providers, partial catalog failure, no duplicate paid attempts |
| Oversized React components and duplicate policy | 07a/b | Three real YAML imports, stale responses, keyboard and reconnect tests |
| Test gaps, single Python version and loose typing | 08 | Split invariants, parity suite, supported-version matrix and coverage report |
| Stale README, empty modules and obsolete exports | 09 | Clean checkout Smoke, CLI help and bundle inspection |
| History repeatedly scans dated records | Deferred | Benchmark synthetic histories before deciding on a rebuildable index |

## Guardrails and review record

Preserve YAML identifiers, dated run identities, verified artifacts, deterministic splits, explicit GPU placement, no silent CPU fallback and separate confirmation for every paid action. Keep historical evaluation results attached to their original protocol. No new training algorithms, Runpod deployment, UI redesign, database migration, paid GPU tests or publication as part of planning.

Keep the review record separate from implementation evidence. Individual delivery and acceptance are tracked in each plan.
