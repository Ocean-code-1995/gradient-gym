---
name: documentation-writing
description: "Write or update Gradient Gym guides, references and explanations, including converting accepted plans to handbook documentation."
---

# Documentation Writing

Use [docs/todos/](../../../docs/todos/README.md) for plans and [docs/handbook/](../../../docs/handbook/README.md) for accepted behavior. Follow [feature planning](../feature-planning/SKILL.md) for approval. Never promote a proposal just because a checklist is complete.

Check the implementation, tests and existing authoritative page. Choose a structure based on the reader's question:

- How-to: prerequisites, minimal runnable command or YAML, expected output, common failure and remedy.
- Reference: exact fields, types, defaults, units, valid combinations, errors and artifact paths.
- Explanation: trace one example through typed inputs, transformations and outputs. Show assumptions and limitations.

Convert the accepted outcome, not the chronology. Preserve useful examples, diagrams, negative findings and reproducibility context. Label synthetic output and separate measured results from planned comparisons. Keep raw private data, credentials and sensitive paths out of examples.

Link from the handbook index and the originating plan. Keep the root README brief. Use Mermaid for simple flows and [Excalidraw](../excalidraw-diagram/SKILL.md) for editable illustrations. Check links, anchors, asset paths and consistency of example IDs and counts. State which commands were actually tested.
