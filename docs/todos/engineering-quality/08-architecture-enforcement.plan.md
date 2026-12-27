# PR 08 — Architecture enforcement and CI

**Merged in #18** · [Checkpoint 1.2.1](README.md) · `test/architecture-enforcement`

**Depends on:** 01 defines rules. 02–07 supply the boundaries and fixtures to enforce.

## Problem and example

The [CI workflow](../../../.github/workflows/check.yml) checks one Python version. [Project metadata](../../../pyproject.toml) declares Python 3.11+, while [Make](../../../Makefile) has a coverage target but no reporting gate. New dependencies could undo the refactors without breaking functional tests.

```
Before: training → pipeline.preparation passes ordinary lint.
After:  boundary test reports importer, forbidden target and suggested owner.
Allowed: pipeline → training; documented type-only references checked separately.
```

## Proposed boundaries

Place dependency rules in `tests/architecture/`, behavioral contracts in `tests/integration/` and UI fixtures beside components. Keep Make targets thin. Prefer a small static import check if it handles relative and deferred imports; use a dedicated tool only if justified. Keep the workflow CPU-only and independent of secrets.

## Phase 2 review · `a407c78`

CI uses Python 3.13 and runs make install, check and web. The all-extras install can mask optional import failures. The lock selects different NumPy versions below and above 3.12; resolution does not prove installation. The supported-version matrix has not been run in this review.

**Decision:** Retain the declared floor pending clean probes. Test core CLI imports without extras and worker imports from src with only the training extra, mirroring launch.py without GPU initialization. Keep Node 22 in one job. Collect coverage in one existing test pass rather than duplicating the suite. Distinguish type-only and deferred imports; enforce Jobs operations, not a blanket ban on Hub access. Block required matrix changes until installation evidence exists.

## Phase 3 handoff

Run the rule examples from 01, parity fixtures from 05, isolated archive test from 06 and dashboard fixtures from 07. Test installed core and extracted worker separately: the latter must not succeed via the checkout or an installed gradient_gym. Keep checks green with existing hardware imports; introduce the no-shim assertion only in 09 alongside migration. Do not require a later PR to fix a newly failing gate.

**Out of scope:** Arbitrary coverage targets, blanket length limits, network benchmarks or automatic changes to GitHub branch protection.

## Phase 4 scope

Keep one enforcement PR. Require offline boundary tests on the existing CI lane. Probe 3.11/3.12 separately before requiring them; if installation fails, report a compatibility follow-up rather than changing the Python floor or blocking unrelated rules. No new coverage threshold.

## Implementation and acceptance

1. [x] Test the rules on intentionally valid and invalid snippets. Cover training/evaluation → pipeline, core → CLI/API, provider SDK leakage and configuration import side effects. Treat type-only imports explicitly.
2. [x] Consolidate PR 05 parity cases into reusable fixtures. Add generated grouped-split cases for disjointness, input order, seeds and empty groups. Run the PR 06 provider suite and PR 07 UI tests in CI.
3. [x] Probe locked installation and training extras on Python 3.11, 3.12 and 3.13. Resolve incompatibilities explicitly before enforcing a matrix. Run Node checks once, not per Python version.
4. [x] Publish coverage summaries without uploading experiment data. Establish baselines before thresholds; tighten mypy incrementally for typed modules and review exceptions.
5. [x] Use isolated environments for core and worker probes (worker: uv sync --locked --no-dev --extra training --no-install-project with PYTHONPATH=src for imports). Assert expected module origins and no accidental checkout or dev dependencies.
6. [x] **Automated:** Run `make check`, `make test-cov` and `make web` in clean environments. Confirm missing optional UI dependencies do not block core imports. Verify matrix failures propagate and synthetic forbidden imports fail.
7. [ ] **Manual:** Inspect a CI summary for each supported interpreter, one dashboard build, visible coverage and actionable rule errors. Confirm tests require no HF credentials, GPU or paid services.

**Implementation evidence:** Approved from `378110c`. [Boundary tests](../../../tests/architecture/test_boundaries.py) check explicit imports (including relative and deferred imports), recognized type guards and reserved Jobs operation names. They do not infer dynamic imports or receiver types. The worker is the only domain composition exception; Hub dataset and model calls remain legal. Example diagnostic: `gradient_gym.training.sft:2 -> gradient_gym.pipeline.preparation: let pipeline coordinate domain operations`. Configuration and schema imports also run in an isolated interpreter.

[Saved-run cases](../../../tests/integration/saved_runs.py) feed the CLI/API parity suite. [Generated split cases](../../../tests/unit/test_group_splits.py) cover order, holdouts, infeasible sizes, Quick subsets and seeds. Mypy checks annotated definitions, Any returns and unused ignores more strictly in config, schemas, splitting, training contracts/registry and provider contracts. No new ignores or coverage threshold.

**Local verification:** On macOS arm64, `python3 scripts/ci/probe.py VERSION` passed for 3.11, 3.12 and 3.13 with temporary paths containing spaces. Each checked a non-editable core install and CLI help, then a training-only worker extracted from the tracked archive without an installed project. A simulated install error propagated. Clean 3.13 `make check` with CI coverage and separate `make test-cov` both passed (211 tests, 82% statement coverage). `make web` passed (17 tests, TypeScript and production build). No Hub access, credentials, paid runs or model execution required. Dependency installation can use the network.

**Hosted verification:** [CI run](https://github.com/Ocean-code-1995/gradient-gym/actions/runs/52081943096) passed all three Python compatibility probes and the offline job (211 tests, 82% statement coverage, Markdown summary written, 17 web tests and one build). Verified via job logs, not manual inspection of the rendered summary. Lower versions probe installation and imports, not the full suite.

**After acceptance:** Document local verification commands in `docs/handbook/engineering-quality.md`.
