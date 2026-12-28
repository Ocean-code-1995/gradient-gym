# Checkpoint 1.2.2 — Statistical evaluation and visualization

**In progress** · Approved for one PR with focused commits. [Roadmap](README.md) · [Design](../statistical-evaluation.md)

Before: a course comparison appears as a log line and Explorer says no paired result. After: open a saved evaluation to see its score bars, reported or recomputed interval, outcome balance, tool behavior and eligible robustness analyses. Example: 94 wins and 47 losses exclude 116 ties in the exact sign test. These are task counts, not generation counts.

Keep the original inference fingerprint and sealed source intact. Validate lineage before reading scores; derive reports under the experiment, not in the run. Share Python analysis between API and CLI. Never infer per-task records from aggregate logs. Keep smoke results diagnostic. Do not pool checkpoints, tune on the course benchmark or estimate training-seed uncertainty here.

## Delivery and acceptance

- [ ] Normalize historical paired and course results with explicit evidence limits.
- [ ] Test exact direction, bootstrap, paired permutation and without-replacement subset stability on deterministic fixtures, including ties and zero baseline.
- [ ] Add validated standalone YAML, CLI, local dashboard operations and versioned JSON/Markdown with source identity. Test damaged inputs and immutable replay.
- [ ] Provide five accessible analysis sections and distinguish aggregate from selectable task-level records in Explorer.
- [ ] Run make check and make web; replay a saved report without inference.
- [ ] Human review: open a course run and confirm the original interval, unavailable task-level controls and export. Open smoke, change the seed, inspect partial subsets and sorted regressions, save a new analysis and verify the source remains intact. Check keyboard, mobile and light/dark themes.

Open question for review: choose any future confirmatory minimum gain before collecting new results. Settings here are exploratory. After explicit acceptance publish the walkthrough in docs/handbook/evaluation-analysis.md.
