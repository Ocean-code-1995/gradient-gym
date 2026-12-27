# Plan 04 (PRs 04a and 04b) — Typed contracts and shared policies

**04a merged · 04b awaiting acceptance** · [Checkpoint 1.2.1](README.md) · Two sequential PRs; land a before branching b.

**Depends on:** 02 and 03 establish evaluation and persistence semantics. Supply contracts to 05–07.

## Problem and example

Quick settings are repeated in [SFT](../../../src/gradient_gym/training/sft.py), [splitting](../../../src/gradient_gym/data/splitting/grouped.py), [overrides](../../../src/gradient_gym/pipeline/experiment.py) and [receipt checks](../../../src/gradient_gym/pipeline/remote_results.py). Many different payloads share `Row = dict[str, Any]`. A change to the step count can invalidate a successful remote run.

```
Before: max_steps = 10; expected_steps = range(1, 11)
After:  profile = resolve_profile(recipe, mode)
        max_steps = profile.max_steps
        expected_steps = profile.training_steps()
```

## Proposed boundaries

Use `config/profiles.py` for pure resolution and a frozen effective profile. Keep versioned external schemas next to their owners, e.g. `execution/contracts.py` for offers, quotes and job state, `artifacts/events/` for observations. Prefer dataclasses internally, Pydantic at external boundaries and TypedDict for stable mappings. Keep flexible types at raw SDK edges; avoid a catch-all `types.py`.

## Phase 2 review · `a407c78`

Reproduced without submitting a job: quotes.validate accepted a Quick training request with 99/1, but grouped.partition with 385 groups produced only four validation groups, below the required eight. The receipt completeness check also looks for metric keys; a null value is not an observation. Positive performance.steps alone does not establish the expected update count.

**Decision:** Share split feasibility before approval and at worker preparation. Use a verified group count, never a guess for unknown datasets. Persist effective limits, cadence and attempts; fingerprint evaluation inputs and sampling, not machine prices. Keep model and accumulation presets separate from Quick policy. Read older receipts by recorded schema; block unverifiable imports with a diagnostic.

## Phase 3 handoff (combined target)

Implement preflight in the existing quote path before 06. After revision pinning, data/ counts distinct task IDs from that exact training split (or verified evidence keyed by dataset, split and revision). The 385-task release warning is not evidence. Use the same grouped allocation arithmetic for preflight and preparation. Block paid Quick training on unavailable evidence or insufficient groups, not probes or course evaluation. Bind count, revision and effective profile to the reviewed bundle; verify on worker. Test changed revisions and no remote writes on rejection.

Keep persisted metric projection in 03. Validate required observations on wire events before projection; pass attempts to 02 without redefining scoring. Ship producer, worker and reader together. For pre-change unversioned jobs use only the known original contract when identifiable; otherwise preserve the record and flag for inspection, never recompute using new defaults or resubmit.

**Out of scope:** New recipe knobs, new algorithms, provider SDK migration and a blanket ban on Any.

## Phase 4 scope

Close the paid preflight gap in the current quote path first. Do not couple this safety fix to a new receipt version.

## Delivery checklists

### 04a — Quick split preflight

Branch: `fix/quick-preflight`

- [x] Extract the current split limits and rounding into a pure data helper used by partition and review. Pin the training revision first. Bind the verified distinct count and revision to the reviewed payload and recheck on worker. Keep the existing receipt format.
- [x] Use offline task-ID fixtures, including duplicates. Reject 99/1, unavailable evidence or a changed revision before paid dispatch. Check exact boundaries, probe/evaluation bypass and development 100/0. Manually inspect a declined quote and zero provider writes.
- [x] Record offline checks, manual results and limitations separately for this PR. Verify the current client and worker still function without the second PR.

### 04b — Effective profiles and receipts

Branch: `refactor/typed-contracts`

- [x] Pass the resolved limits into the 04a helper without a second default. Ship typed preview, saved settings, bundle, trainer and receipt reader together. Leave SDK type conversion to 06b.
- [x] Vary cadence once and check every consumer. Reject null, nonfinite and incorrect counts; retain zero. Exercise an identifiable old job and an unknown schema. Inspect the default 10 updates and 5 validations.
- [x] Record offline checks, manual results and limitations separately for this PR. Re-run the first PR’s fixtures before closing the plan.

## Combined acceptance reference

The checks below detail the two scopes above, not a third PR.

- Inventory producers and consumers of high-risk dictionaries. Prioritize approval, receipts and metrics over rewriting every row. Record field units, optionality, version and error behavior.
- Resolve group limits, step cap, validation cadence and attempts once. Preserve Quick 16/8 groups, 10 updates and validation every two; distinguish full, no-validation and synthetic modes.
- Persist effective settings with the run and bind them to the reviewed request. Use the recorded settings when reconciling jobs, not later defaults. Specify how already-started jobs are read.
- Return typed previews for the dashboard; keep wire names stable and distinguish missing from zero. Keep YAML IDs and `TrainingMethod` unchanged.
- Cover 99/1 rejection before approval, Quick minimum boundaries and development 100/0. Require finite non-null observations (zero valid) and matching performance.steps; reject missing, extra or off-cadence updates.
- **Automated:** Parametrize profiles across split, trainer arguments, overrides and receipt expectations. Change one fixture cadence and assert every consumer agrees. Reject malformed, nonfinite and unknown-version external data.
- **Manual:** Inspect a synthetic Quick preview and receipt together. Expect exactly 10 updates and 5 validation observations; confirm a 100/0 development preview schedules no validation.

**04a evidence:** On base `3237367` the fake Jobs API accepted 99/1 (HTTP 200). It now returns 400. A manual fake review with 1,380 rows and 385 distinct IDs reported 381 train and 4 validation IDs, below the Quick minimum of 8 validation IDs. No run, provider writes or jobs were created. The approved payload binds the pinned recipe revision and training_groups; preparation compares both before tokenization. No receipt format change.

Offline `make check` passed (85 tests, lint, formatting, types, lock); `make web` passed (4 tests, TypeScript, build). Includes exact 16/8 boundaries, duplicate and malformed IDs, changed releases and revisions, missing evidence, 100/0 development, probe and evaluation bypass. Quick review requires the datasets training dependency and may populate the local public dataset cache. No real Hub, GPU or paid test. Merged in PR #10.

**04b evidence:** The local preview, request, training quote, bundle, overrides and training receipt share a version 1 effective profile. Group limits count distinct tasks; null means all allocated groups. Step limits and cadence count optimizer updates; null means epoch-based training or no periodic validation respectively. With validation data, SFT evaluates at finish if needed. Attempts are per local evaluation task (zero for training only); the official course evaluator has its own protocol. Smoke is synthetic.

Receipt v1 checks the stage and attempt key. Training additionally checks the recorded profile, finite observations, update count and performance (seconds, parameter count and optional peak bytes). A missing or null required measurement fails; zero is valid. Unversioned imports require the pre-change bundle file inventory and course digest, plus reviewed count evidence for Quick. This identifies the supported layout, not the contents of arbitrary modified source files. Unknown contracts fail with an inspection diagnostic and no automatic resubmission.

Manual offline API review paired Quick (16/8 groups, one attempt) with a synthetic receipt: updates 1–10 and validation at 2, 4, 6, 8, 10. Development 100/0 returned no cadence and zero attempts. A changed cadence fixture checks steps 3, 6, 9 and final step 10 after defaults change back. Offline `make check` passed (103 tests including 04a, lint, formatting, types and lock). `make web` passed (4 tests, TypeScript, production build). No live Hub, GPU or paid run. Human acceptance pending.

**After acceptance:** Explain requested versus effective settings in `docs/handbook/experiment-profiles.md`.
