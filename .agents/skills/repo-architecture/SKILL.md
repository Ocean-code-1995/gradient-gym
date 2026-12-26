---
name: repo-architecture
description: "Decide module ownership, dependencies or package boundaries when adding or refactoring Gradient Gym code."
---

# Repo Architecture

Consult the [project design](../../../docs/architecture.md) and [checkpoint sub-plan](../../../docs/todos/certificate-1-checkpoint-1.architecture.md). Compare with current code: the proposed map is not a scaffolding requirement.

- Under src/gradient_gym/, cli/ parses arguments and renders output. Python callers and CLI use the same pipeline/ operations. Core code returns typed results and raises domain errors without printing or exiting.
- config/ resolves YAML and explicit overrides; schemas/ describes messages, tools and traces independently. Neither imports runtime services.
- data/ owns loading, validation, preprocessing, splitting, tokenization and inspection. Report defects without mutating inputs; only explicit preprocessing policies remove examples.
- losses/ owns objective selection and compatibility. execution/ owns device selection, capabilities and placement diagnostics. artifacts/ owns persistence, manifests and fingerprints.
- Keep Hub, filesystem, tokenizer and hardware interfaces replaceable by offline fixtures. CLI and dashboard are consumers, never required dependencies for library use.

Prefer cohesive domain names to generic utils. Add packages only as responsibilities appear. Keep examples in configs/experiments/ and test fixtures under tests/. For new boundaries, verify Python and CLI paths agree and imports do not initialize models or start jobs.
