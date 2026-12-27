# Plan 05 (PRs 05a and 05b) — Experiment orchestration

**05a merged · 05b awaiting acceptance** · [Checkpoint 1.2.1](README.md) · Two sequential PRs; land a before branching b.

**Depends on:** 02–04 provide scoring, storage and profile contracts. Expose shared operations for 06 and 07.

## Problem and example

[experiment.py](../../../src/gradient_gym/pipeline/experiment.py) controls subprocesses, locking, baselines, evaluation and smoke replay. [API submission](../../../src/gradient_gym/api/app.py) checks saved runs differently from the [CLI](../../../src/gradient_gym/cli/main.py). Training and evaluation import orchestration helpers.

```
Before: HTTP checks source files; CLI rebuilds a request; submit starts a process.
After:  operation = validate_operation(request, run_store)
        return submit(operation)  # same operation for both adapters
```

## Proposed boundaries

Keep `pipeline/experiment.py` responsible for order. Extract `pipeline/submission.py`, `pipeline/workers.py` and `pipeline/smoke.py` as needed; retain the existing subprocess entry point. Use `evaluation/protocol.py` from 02 and move reuse checks to `evaluation/baseline.py`. Move prepared-input verification to `data/` and cancellation checks to `execution/`. Group CLI commands and API routes by use case; keep transport and loopback controls in their adapters.

## Phase 2 review · `a407c78`

The API checks a candidate or prepared input, while run_real copies resolved.json, prepared.json, dataset-report.json and split-manifest.json for saved sources. The CLI rebuilds requests separately; --compare-base is parsed but --fresh controls reuse. execute reads the request before its failure handler. pipeline/analysis.py also combines replay selection, calculation and persistence.

**Local source policy:** Require a sealed, successful, non-synthetic local parent with all four verified files for saved local actions. Resume starts training from the base using prepared data, not optimizer state; it needs no retained candidate. Evaluate and fresh additionally need tasks, a retained candidate matching its digest and valid performance metadata. Fresh bypasses cached baseline results. Reject failed, interrupted or incomplete parents before registration. Keep remote checkpoint actions separate.

## Phase 3 handoff (combined target)

Expose allowed actions and rejection reasons through the existing run detail API. Keep wire changes additive and test the current dashboard until 07 consumes them. Resume covers prepare, baseline, run and resume parents meeting the verified-input rule, including training-only development. Validation-only output lacks prepared data. Preserve --compare-base as an explicit request for the default comparison; --fresh forces new baseline inference. Recheck at submission and before reading mutable files. Test that a failed child cannot modify the parent inventory or publish a successful evaluation.

Keep remote SDK calls in place until 06. Define shared request identity and local lifecycle here, not a second remote state machine. Consume the protocol from 02, verify baseline eligibility in evaluation/ and leave file publication to 03.

**Out of scope:** Changing optimization behavior, remote dispatch details, scheduler infrastructure or renaming user-facing actions.

## Phase 4 scope

Change action eligibility separately from moving workers. Keep request and error behavior stable during the second change.

## Delivery checklists

### 05a — Saved-run eligibility

Branch: `fix/run-eligibility`

- [x] Centralize action checks across CLI, API, preview and submission. Include action availability in run details and adapt strict clients now. Keep existing process boundaries.
- [x] Drive the source matrix via both adapters, including expired retention, changed files, successful prepare with retention disabled, failed runs and fresh versus cached baselines. Manually verify a denied operation starts no worker and creates no record.
- [x] Record offline checks, manual results and limitations separately for this PR. Verify the current client and worker still function without the second PR.

### 05b — Worker and evaluation orchestration

Branch: `refactor/experiment-orchestration`

- [x] Extract process, cancellation and evaluation boundaries. Isolate replay output from calculation. Move only adapter code needed to remove duplicated orchestration; no wholesale route reshuffle.
- [x] Run parity fixtures plus malformed request, busy worker, failed launch, cancellation, baseline reuse and missing candidate cases. Run temporary Smoke and reopen the report. Verify failure cannot seal a successful child.
- [x] Record offline checks, manual results and limitations separately for this PR. Re-run the first PR’s fixtures before closing the plan.

## Combined acceptance reference

The checks below detail the two scopes above, not a third PR.

- Characterize run, validate, prepare, baseline, resume, evaluate, fresh and smoke flows including failure and cancellation.
- Share source eligibility, profile, recipe, retention and operation checks across preview and submit. Revalidate at submission before reserving a run. Preserve idempotency and explicit root selection.
- Extract process lifecycle and evaluation policy. Keep fresh-process GPU release, busy-worker handling, baseline fingerprints, recovery and finalization order intact.
- Remove upward imports from training and evaluation. Keep recipe validation lightweight: move pure method identifiers below runtime registration if needed and test registry agreement.
- Test each source/action combination, including prepared-only and deleted candidates. Specify --compare-base behavior, finalize malformed worker requests as failures and isolate analysis replay from report writes without changing output.
- **Automated:** Drive matching CLI and TestClient requests with fake workers. Check identical decisions for missing prepared data, modified candidates, incompatible recipes and duplicates. Test fresh versus reused baseline, cancellation and failed launch.
- **Manual:** Run local Smoke in temporary storage; reopen its report. Submit an invalid saved-run operation through both adapters and expect rejection without a new run or worker.

**05a evidence:** Implemented with approval on top of PR #11. Local run details return `actions` with a null value for each permitted action and a reason string otherwise. Preview and submission check the selected root, sealed request, profile, recipe and prepared inputs. Evaluation additionally verifies retained weights and performance. Only run details and saved operations perform these integrity checks; hashing large checkpoints can take time. Sources lacking a recorded effective profile cannot be reused.

Offline `make check` passed (130 tests, lint, formatting, types, lock). `make web` passed (5 tests, TypeScript, production build). The source matrix exercises 23 cases across CLI, preview, repeated API submission and details. Additional checks cover conflicting keys, data changed after preview, cached versus fresh base inference, a metadata change during inference, and failed-child isolation.

Manual check: run `gradient-gym run configs/experiments/mbpp-sft.yaml --profile smoke --output-dir DIR` in temporary storage, then `gradient-gym report --evaluation ID --output-dir DIR`. The synthetic report reopened. Both `evaluate --run ID --compare-base` in that root and a loopback TestClient submission refused synthetic reuse (CLI exit 2, HTTP 400). One original run remained, with zero API worker launches. No real GPU, Hub or paid job. Merged in PR #12.

**05b evidence:** Implemented with approval from main at `724aa55`. Submission, process launch, lifecycle and Smoke now have separate owners. The existing worker entry point remains unchanged. Training and evaluation use data verification and execution cancellation directly. Evaluation owns baseline eligibility; analysis verifies lineage and computes results before artifact publication. The evaluator source fingerprint changes with this refactor: previous reports remain replayable, but an older baseline may require new inference.

Offline `make check` passed (140 tests, including 05a parity, lazy method discovery, missing or malformed requests, failed launch, lock contention, cancellation, missing weights, baseline reuse, failed-child isolation and rejected replay; lint, formatting, types, lock). `make web` passed (5 tests, TypeScript and production build). A failed record with an unreadable request remains available by ID through the artifact reader; it cannot supply a dashboard recipe.

Repeated the temporary CLI Smoke and report commands above with a detached worker. Both commands exited 0 and showed the same synthetic results. CLI and loopback API denied reuse (exit 2 and HTTP 400); one original record remained and the API launched no worker. No live GPU, Hub or paid run. Human acceptance pending.

**After acceptance:** Update the operation and recovery examples in `docs/handbook/mbpp-sft.md`.
