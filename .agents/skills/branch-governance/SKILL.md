---
name: branch-governance
description: "Choose a branch, plan a PR, or review publishing and CI policy in Gradient Gym."
---

# Branch Governance

Inspect status, current branch, remotes and actual checks first. Preserve unrelated edits. If main is unborn, report that normal branching needs an initial commit; do not invent history or a remote.

Prefer short-lived feature/, fix/, docs/, test/, refactor/ or chore/ branches targeting main. Use a lowercase hyphenated slug, e.g. feature/grouped-dataset-splitting. No codex/ prefixes or permanent develop branch. Reuse a suitable existing branch.

Use [commit conventions](../commit-messages/SKILL.md) for PR titles. Explain the outcome, verification and untested hardware. Check results against the current head. Distinguish recommendations from enforced GitHub rules. Never bypass checks or overwrite user work.

Keep routine CI offline and CPU-only with synthetic fixtures. Live Hub, GPU and paid jobs require separate opt-in. Implementation approval alone does not authorize commits, pushes, merges or repository settings changes.
