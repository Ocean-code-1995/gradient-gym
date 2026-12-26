---
name: feature-planning
description: "Plan or resume features and substantial design, experiment or workflow changes. Skip read-only reviews and mechanical corrections."
---

# Feature Planning

Search [todos](../../../docs/todos/README.md) and the [handbook](../../../docs/handbook/README.md) before adding a plan. Use docs/todos/<topic>.plan.md for one independently verifiable outcome. Link optional architecture sub-plans; keep one authoritative acceptance checklist.

Start with Draft status, the problem and a concrete before/after example. Include scope and exclusions, relevant contracts, design decisions, open questions, ordered implementation checklist, automated checks, manual acceptance steps with expected results and intended handbook destination.

1. Present the saved plan and wait for explicit implementation approval. Reuse recorded approval within unchanged scope. Record it and mark In Progress; revisit material changes before implementing them.
2. Check off only verified work. Record commands, results and limitations separately from human acceptance. Do not start paid jobs on the strength of implementation approval.
3. When verified, mark Awaiting acceptance in place. Give reproducible test steps and ask the user to confirm. Reopen failed items. Passing checks are not user acceptance.
4. After explicit acceptance, use [documentation writing](../documentation-writing/SKILL.md) to convert verified behavior into a handbook guide. Record acceptance, link the guide, update the roadmap and mark complete. Preserve original experiment rationale and outstanding follow-ups.
