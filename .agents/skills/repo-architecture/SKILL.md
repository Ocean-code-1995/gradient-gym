---
name: repo-architecture
description: "Decide module ownership, dependencies or package boundaries when adding or refactoring Gradient Gym code."
---

# Repo Architecture

Consult the [project design](../../../docs/architecture.md) and [checkpoint sub-plan](../../../docs/todos/certificate-1-checkpoint-1.architecture.md). Compare with current code: the proposed map is not a scaffolding requirement.

- Under src/gradient_gym/, cli/ parses arguments and renders output. Python callers, CLI and api/ use the same pipeline/ operations. Core code returns typed results and raises domain errors without printing or exiting.
- config/ resolves YAML and explicit overrides; schemas/ describes messages, tools and traces independently. Neither imports runtime services.
- data/ owns loading, validation, preprocessing, splitting, tokenization and inspection. Report defects without mutating inputs; only explicit preprocessing policies remove examples.
- losses/ owns objective selection and compatibility. execution/ owns device selection, capabilities and placement diagnostics. artifacts/ owns persistence, manifests and fingerprints.
- Keep Hub, filesystem, tokenizer and hardware interfaces replaceable by offline fixtures. CLI and dashboard are consumers, never required dependencies for library use.

Prefer cohesive domain names to generic utils. Add packages only as responsibilities appear. Keep examples in configs/experiments/ and test fixtures under tests/. For new boundaries, verify Python and CLI paths agree and imports do not initialize models or start jobs.

## Document ownership at the boundary

For a significant module, identify the workflow it serves, what it produces, the next consumer and the responsibility it leaves to that consumer. For a class, explain its lifetime and invariants. Use one relevant handoff, not the entire call graph. For example, DataPipeline prepares inputs without a run directory; pipeline.preparation persists them. An Evaluator yields observations; the worker records them and paired comparison interprets them.

Document shared obligations on the interface, including identity and failure semantics. Describe only implementation-specific policies on concrete classes. Do not introduce an abstraction, import or dependency just to explain another module.

## Dependency review

Target direction: CLI/API → pipeline → domain modules. Put each rule in one place: for example, data/ decides split feasibility, pipeline/ applies it before dispatch, and the dashboard presents the result. Keep provider SDK calls behind narrow adapters; translate vendor payloads there, not in business logic. Hub dataset access is not a Jobs lifecycle operation.

**[Boundary checks](../../../tests/architecture/test_boundaries.py)** cover explicit imports, not arbitrary dynamic resolution:

- Reject training/ or evaluation/ importing pipeline/, and core modules importing cli/ or api/. Resolve relative and function-local imports too. A deferred `from gradient_gym.pipeline.preparation import verified` inside training still violates the rule.
- Allow annotation-only references under `TYPE_CHECKING`, as in [training/base.py](../../../src/gradient_gym/training/base.py). The lazy factory in [training/registry.py](../../../src/gradient_gym/training/registry.py) is a legal runtime dependency on its implementation, not a type-only exception. Keep [registry discovery tests](../../../tests/unit/training/test_registry.py) free of eager ML imports.
- [execution/worker.py](../../../src/gradient_gym/execution/worker.py) composes preparation and training and may call pipeline/. Do not exempt all of execution/. [execution/launch.py](../../../src/gradient_gym/execution/launch.py) must bootstrap with the standard library before dependencies are installed.

**Reviewer judgment:** Around 300 lines per module, ask which responsibilities change independently. Explain the reason to split or retain in review; length alone never fails a check. Require a concrete second use or an isolation need in tests before adding an abstraction. For new dependencies, name the missing capability, the existing alternative and the impact on core imports and worker packaging. See [Python](../python-engineering/SKILL.md) and [React](../react-ui/SKILL.md) for worked examples.
