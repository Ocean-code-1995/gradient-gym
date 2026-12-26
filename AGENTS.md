# Gradient Gym repository instructions

Gradient Gym is a Python-first post-training library in early development. Check current code and tests before describing capabilities. The [roadmap](docs/todos/README.md) and [checkpoint architecture](docs/todos/certificate-1-checkpoint-1.architecture.md) describe proposed work, not shipped functionality.

## Working agreement

Keep plans in docs/todos/. Present new features and substantial changes for explicit approval before implementation. Verify the outcome and ask for user acceptance before converting the plan into [handbook documentation](docs/handbook/README.md). Do not infer acceptance from passing tests. Read-only reviews and mechanical fixes do not need new plans.

Use focused offline checks with synthetic data. Inspect Makefile for actual coverage: `make check` covers Python lint, formatting, types, tests and offline lock verification. The configured pre-commit hook runs that target only. `make web` separately installs locked dashboard dependencies, runs tests, type-checks and builds. PR CI runs both targets. Neither runs real training. Do not initiate remote jobs, paid runs, publication or Git writes without corresponding authorization. Keep credentials, private data and generated checkpoints out of Git. Preserve unrelated edits.

## Repository skills

Read only applicable canonical instructions before related work. The presence of a skill does not imply its target feature is implemented.

- [branch-governance](.agents/skills/branch-governance/SKILL.md) — Choose a branch, plan a PR, or review publishing and CI policy in Gradient Gym.
- [commit-messages](.agents/skills/commit-messages/SKILL.md) — Draft or review commit messages and PR titles from the relevant Git diff.
- [feature-planning](.agents/skills/feature-planning/SKILL.md) — Plan or resume features and substantial design, experiment or workflow changes. Skip read-only reviews and mechanical corrections.
- [documentation-writing](.agents/skills/documentation-writing/SKILL.md) — Write or update Gradient Gym guides, references and explanations, including converting accepted plans to handbook documentation.
- [repo-architecture](.agents/skills/repo-architecture/SKILL.md) — Decide module ownership, dependencies or package boundaries when adding or refactoring Gradient Gym code.
- [python-engineering](.agents/skills/python-engineering/SKILL.md) — Write, test or review Python code in Gradient Gym, including typing, numerical behavior, errors and API design.
- [ml-experimentation](.agents/skills/ml-experimentation/SKILL.md) — Design or review dataset preparation, reproducible training runs, ablations and statistical comparisons.
- [prompt-versioning](.agents/skills/prompt-versioning/SKILL.md) — Change, compare or roll back saved training prompts, evaluation instructions, tool descriptions or chat templates. Excludes skill and documentation edits.
- [react-ui](.agents/skills/react-ui/SKILL.md) — Design, implement or review React dashboard views, live charts, subscriptions, accessibility and browser interactions.
- [typescript](.agents/skills/typescript/SKILL.md) — Define or review strict TypeScript types, dashboard API contracts, SSE parsing and event reconciliation.
- [repository-automation](.agents/skills/repository-automation/SKILL.md) — Create or change developer scripts, Make targets, Git hooks, CI automation and skill tooling.
- [excalidraw-diagram](.agents/skills/excalidraw-diagram/SKILL.md) — Create or revise editable Excalidraw technical diagrams and inspect rendered PNG previews for Gradient Gym.
