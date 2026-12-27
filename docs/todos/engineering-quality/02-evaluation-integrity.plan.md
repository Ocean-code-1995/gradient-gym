# PR 02 — Evaluation integrity

**Awaiting acceptance** · [Checkpoint 1.2.1](README.md) · `fix/evaluation-integrity`

**Depends on:** 01 merged; PR 02 approved on base `caea2ec`. Update the existing serializer here; 03 preserves that contract.

## Problem and example

The [local harness](../../../src/gradient_gym/evaluation/evaluators/mbpp.py) shows the first test and scores it too. [Baseline validation](../../../src/gradient_gym/pipeline/experiment.py) and [paired comparison](../../../src/gradient_gym/evaluation/comparison/paired.py) independently derive seeds. [Sealing](../../../src/gradient_gym/artifacts/analytics.py) assumes local bootstrap defaults even for imported results.

```
Synthetic task: shown passes, two unseen tests fail.
Expected: 1/3 all tests, including the shown example.
Old runs keep their original numerator, denominator and protocol.
```

## Proposed boundaries

Create `evaluation/scoring.py` for visible/scored partitioning and `evaluation/seeds.py` for the current derivation. Keep protocol identity with evaluation, serialization with artifacts. Keep the [course workflow](../huggingface-jobs.plan.md) separate. Do not claim equivalence between local development and official results.

## Phase 2 review · `a407c78`

The [pinned evaluator](https://github.com/huggingface/training-agents-course/blob/65b2aa74e5b3e6bb1abaea2228ee7cdb3220a4c1/scripts/unit1/evaluate.py#L215-L248) matches the SHA-256 in execution/deployment.py. Like harness.py, it shows the first test and scores the entire list. This does not make local splits equivalent to the course benchmark. The pinned comparison uses 5,000 draws and seed 0, but a baseline-only run does no paired bootstrap. A separate offline replay can use different settings.

**Decision:** Preserve all-tests scoring and prompt text. Hidden-only scoring (0/2) would be a different research protocol, outside this fix. Only attribute imported settings with verified provenance.

## Phase 3 handoff

Implement provenance end to end in the current producer and seal_evaluation before 03 extracts storage. Record comparison origin and protocol digest; omit bootstrap fields for baseline-only or unknown settings, preserving a known seed of zero. Keep replay settings on the new analysis, never edit the source. Freeze an old report fixture for 03. Own protocol construction and seed derivation here; 05 moves orchestration callers, not policy. Read historical IDs for display and replay but never reuse an incompatible baseline.

**Out of scope:** Changing the external course script, real inference, new statistical methods or rescoring saved runs.

## Phase 4 scope

Keep protocol identity, existing serializer updates and replay tests atomic. A partial change could label old results with new settings. If compatibility fails, stop new reuse; do not rewrite saved manifests.

## Implementation and acceptance

1. [x] Freeze representative current outputs and the existing seed formula `(seed + task_id * 101 + attempt) % 2**32` as regression fixtures.
2. [x] Specify a versioned local scoring policy. Use the same scored subset for execution and denominator. Reject tasks with no scored tests before inference; do not silently drop them.
3. [x] Include scoring and seed policy identities in the protocol fingerprint. Reject baseline reuse and cross-protocol comparisons after changes. Preserve historical offline replay without rewriting files.
4. [x] Pass actual analysis settings into sealing. For imported summaries mark the source and omit unknown settings; never synthesize attempts. Update metric explanations and affected examples.
5. [x] Test baseline-only, pinned comparison, unknown import and custom replay separately. Check that protocol() covers scoring and seed helpers even if moved below a subpackage; its current file scan is shallow.
6. [x] **Automated:** Extend `tests/test_loop.py`, `tests/test_artifacts.py` and analytics/Jobs fixtures: shown-only pass, empty scored set, repeated seeds, incompatible cache, legacy replay and imported metadata.
7. [x] **Manual:** Replay a synthetic old report and inspect a new one. Expect unchanged historical results, an explicit all-tests policy and 1/3 for the example. Inspect an imported summary for no invented bootstrap values.

**Implementation evidence:** Offline `make check` passed (64 tests, lint, formatting, types and lock). `make web` passed (4 tests, TypeScript and production build). Three Transformers deprecation warnings; npm reported five dependency vulnerabilities and Vite flagged bundle size. Dependency remediation is separate.

**Offline walkthrough:** Run `uv run --no-sync pytest tests/integration/test_analytics.py tests/integration/test_jobs.py::test_backfill_and_evaluate --basetemp=<new-empty-directory>` with a fresh disposable directory. Inspected the resulting manifests and reports: the Quick fixture showed 33.33% in both arms, 5,000 draws and seed 0. The recognized course import recorded the same bootstrap settings; the unknown script and baseline omitted them. The historical 1/3 versus 2/3 fixture survived a 10,000-draw replay byte-for-byte. No hardware, real inference or live Jobs validation. Human acceptance pending.

**After acceptance:** Update `docs/handbook/mbpp-sft.md` with the scoring rule and comparability limits.
