---
name: commit-messages
description: "Draft or review commit messages and PR titles from the relevant Git diff."
---

# Commit Messages

For commits inspect the staged diff; for PRs inspect the complete diff against the intended base. Do not include unrelated working tree edits. With no staged changes, label suggestions as provisional.

Use `type(scope): imperative summary` with optional lowercase hyphenated scope and a concise lowercase opening. Choose feat, fix, docs, infra, chore, refactor, test or ci by intent. Aim for a subject within 72 characters.

- `feat(data): keep solutions to each task in one partition`
- `fix(tokenization): mask padded labels before computing loss`

Keep one outcome per commit. Explain material tradeoffs or compatibility changes in the body. Do not assume a validator exists. Drafting does not authorize staging or publication.
