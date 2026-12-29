# Checkpoint 1.2.4 — Evaluation observation integrity

**Awaiting acceptance · implementation approved · one PR after [1.2.3](course-evaluation-visuals.plan.md), before [Runpod](runpod.plan.md).** [Roadmap](README.md) · [Architecture](../architecture.md#retrospective-evaluation-analysis)

**Problem.** Local evaluations retain attempts. The pinned course launcher collects summary lines; a verified course summary is not proof of individual scores. Before: a completed course run has a gain and interval but no rows to inspect. After: explicitly distinguish summary-only results from verified observations, expose eligible rows and replay them offline. Never reconstruct historical attempts.

## Compatibility gate

First audit the [pinned script](https://github.com/huggingface/training-agents-course/blob/65b2aa74e5b3e6bb1abaea2228ee7cdb3220a4c1/scripts/unit1/evaluate.py), output permissions and existing worker transport. Record whether a supported export supplies task IDs, attempt indices, roles and score counts without changing the audited command, code, scoring, model settings or certificate workflow.

- **Supported and permitted:** collect only structured, allowlisted observations from the same job. Preserve the original report independently. Prove parity on offline fixtures before offering the capability. Remote validation requires separate explicit cost approval.
- **Not supported or uncertain:** ship the integrity checks, local evidence UI and honest aggregate fallback in this PR. Document the blocker. Do not patch the official script, scrape responses, infer rows from averages, silently rerun inference or claim remote capture works. A modified, separately versioned non-course evaluator would require a new decision, not an automatic follow-up.

## Evidence flow

```mermaid
flowchart TD
  A[Verified evaluation and protocol] --> B[Original report]
  A --> C{Attempt artifact expected?}
  C -->|No| D[Summary only]
  C -->|Yes| E{Inventory, identity, pairs and scores valid?}
  E -->|No| F[Explain failure, block row export and replay]
  E -->|Yes| G[Verified attempts.parquet]
  G --> H[Task means and offline analysis]
  G --> I[Attempt table and export]
  H --> J[1.2.3 charts]
```

### Contracts and ownership

- Reuse the existing experiment inventory and reader. The worker transports an optional bounded artifact with schema version, size, digest and job identity, not a stream of raw text. Validate paths, size, schema and lineage before import. Exclude prompts, completions, test code, environment and secrets. Never publish to the Hub as part of this feature.
- Within a sealed evaluation, require exactly one row per (role, task ID, zero-based attempt). Reuse `attempts.parquet` fields: protocol digest, role, task_id, attempt, passed, total and score. Include seed only if actually recorded; check declared seed policies. Matching indices do not imply matching generation seeds. Tie the protocol to both model revisions, dataset/task set, scorer, harness, decoding and attempt budget. Unavailable optional metadata stays unknown.
- Match the frozen ID set, not just the row count. Require both roles, expected attempt ranges, consistent positive test totals per task, integer counts, 0 ≤ passed ≤ total and finite score = passed / total. Validate before sealing and again before replay or export. Commit the manifest last. Do not mutate old inventories, silently repair records or let a failed check downgrade an expected artifact to summary-only.
- Preserve scoring of valid wrong answers, truncations and tool errors per protocol; they are not missing observations. Infrastructure failure, missing scores, duplicate IDs or mismatched protocols block paired replay. If a separate original report is independently verified, keep it visible with an explicit warning.
- Average attempts within task and role, then compare matched task means. For the course: 257 tasks × 3 attempts × 2 roles = 1,542 rows, **257 paired differences**. Compare recomputed scores, gain and outcome counts with the original at documented rounding precision. Do not assume bootstrap draws match unless ordering, seed and method match. Never replace the official interval with a local preview.
- Keep remote ingestion in execution/provider and artifact adapters. Extend pipeline/evidence.py to check verified capabilities rather than assuming every course origin has rows. Reuse paired validation and the existing statistics service. Keep post-hoc code outside fingerprinted evaluation/ where possible; document baseline invalidation and test historical replay if that boundary changes.
- Expose typed evidence status, counts and safe reason codes through the root-scoped run API. Read attempt pages on demand; use existing session controls for analysis and authorize export against the selected run and verified inventory, never a client path. Prevent cross-root access. Export only approved columns. CLI and dashboard must agree on eligibility. Separate explicit saves from read-only preview.

## Run detail wireframes

Illustrative complete record, with synthetic task rows. Display attempts starting at 1. Attempt columns show a comparison by index, not independent statistical pairs.

```text
Evaluation evidence                                        ⓘ
257 tasks · 3 attempts per model · 1,542 / 1,542 observations
✓ Matching protocol    ✓ Complete pairs    ✓ Verified inventory

[ Individual tasks ] [ Generation attempts ]
Task     Attempt      Base      SFT      Gain (pp)
001         1         50%       100%       +50
001         2         25%        75%       +50
001         3         75%       100%       +25
                           [Export Parquet] [Reanalyse offline]
```

Task view: show one row of means per task, sorted by gain, linked to its attempts. Reuse the existing task table and 1.2.3 chart; do not duplicate results. Reanalysis opens the existing settings and labels newly computed distributions as local. It never starts a job.

```text
Evaluation evidence · Course summary only                  ⓘ
257 tasks × 3 attempts per model · individual rows not retained
Reported interval available. No task replay or row export.
                                              [Original report]

Evaluation evidence · Incomplete (illustrative)
1,541 / 1,542 rows · missing SFT task 001, attempt 3
Replay and export blocked. Verify the evaluation inventory.
                                                      [Verify]
```

Use existing InfoHint, theme tokens, keyboard-operable selectors and responsive tables. Separate summary-only, incomplete and failed-integrity statuses in text. Clear cached rows on run/root changes; never show stale data during loading or failure.

## Implementation and acceptance checklist

- [x] Audit the export contract and retention rights. Record the supported or fallback decision above, including the pinned revision and parity evidence. No new provider permissions by default.
- [ ] Define evidence capabilities and synthetic fixtures for local complete, historical aggregate, unsupported, incomplete and corrupt results. Implement safe remote transport only if the gate passes.
- [ ] Validate manifest, source identity, row keys, scoring and aggregate parity. Test reordered rows, wrong roles, swapped IDs with identical counts, duplicates, missing attempts, unknown seeds, invalid totals, nonfinite scores and digest mismatches.
- [ ] Wire verified export, grouped analysis and preview/save into the existing pipeline and API. Test path and root isolation, interrupted writes, unauthorized access, immutable replay and rejection of unverified rows.
- [ ] Build the panel and task/attempt drill-down. Test eligibility, pagination, late responses, accessibility and chart availability. Verify replay against hand-calculated task means, not generation-level inference.
- [x] Run make check and make web with offline fixtures. Record commands, results, limitations and any separately authorized live validation. No paid run is part of acceptance by default.
- [ ] Manual: open the historical course run. Expect the unchanged reported gain and summary-only note, no fabricated rows or export. On a complete fixture, inspect attempts and compare the exported counts, task means and offline replay. Confirm preview leaves source files untouched.
- [ ] Manual: open an incomplete fixture. Expect the specific reason and blocked actions. Switch runs and roots, resize to mobile, check keyboard, focus, light/dark/system and reduced motion.
- [ ] After explicit acceptance, document verified support and limitations in docs/handbook/evaluation-evidence.md and link the handbook index.

**Compatibility audit:** Pinned revision 65b2aa74e5b3e6bb1abaea2228ee7cdb3220a4c1 exposes aggregate scores and optional printed trajectories, not structured attempt IDs and test counts. The worker filters summary lines. No supported structured export or permission for trajectory retention established. Use the summary-only fallback; no remote capture or parity claim.

**Verification:** make check (260 Python tests), make web (26 dashboard tests and production build). Synthetic replay covered session and root restrictions, unknown tasks, attempt indexing, safe export columns and damaged artifacts. Manual acceptance and live remote validation not performed. Official course runs remain summary-only.
