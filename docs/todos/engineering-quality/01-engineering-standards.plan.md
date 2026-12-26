# PR 01 — Engineering standards

**Awaiting acceptance** · [Checkpoint 1.2.1](README.md) · `chore/engineering-standards`

**Depends on:** Phase 5 approved by the maintainer, starting with PR 01. No code prerequisites.

## Problem and example

The [Python rules](../../../.agents/skills/python-engineering/SKILL.md) already flag long functions. The [React rules](../../../.agents/skills/react-ui/SKILL.md) focus on behavior. Neither file alone tells a reviewer when to extract a component or how to justify a new dependency.

```
Before: Split Compute.tsx because it is long.
After:  Extract quote expiry and approval into useJobReview.
        Test expiry without rendering hardware selection.
```

## Proposed boundaries

Keep [AGENTS.md](../../../AGENTS.md) as a routing index. Put ownership and dependency direction in `.agents/skills/repo-architecture/SKILL.md`, Python contracts in `python-engineering`, UI ownership in `react-ui` and wire parsing in `typescript`. Keep the [architecture](../../architecture.md) authoritative for design, not a second style manual.

## Phase 2 review · `a407c78`

The Python guidance already treats length as a review prompt. Compute.tsx contains Machine, Compute and RemoteRun; judge each component by the state and effects it owns. The dashboard is shipped, despite planning language in the skills. The pre-commit hook invokes make check; make web separately runs frontend tests and builds.

**Decision:** Allow annotation-only Recipe references under TYPE_CHECKING in training/base.py. Count deferred imports as runtime edges, including the factory in training/registry.py. Preserve its lazy loading, not a blanket exemption for local imports. Document worker composition entry points by name. No individual blocker; pass the allowed edges to 08.

## Phase 3 handoff

Document the allowed runtime direction: CLI/API → pipeline → domain modules. Name execution/worker.py as a composition entry point (it invokes preparation and training); do not exempt execution/ as a package. Keep execution/launch.py independent of installed application dependencies during bootstrap. Give 08 positive and negative examples, including a deferred forbidden import. No runtime moves here.

**Out of scope:** Runtime refactors, new CI gates, wholesale style rewrites or new skills.

## Phase 4 scope

Keep standards together: this is documentation only. Use one worked Python and React example; defer enforcement to 08.

## Implementation and acceptance

1. [x] Compare existing guidance with [checkpoint conventions](../certificate-1-checkpoint-1.architecture.md#engineering-conventions); remove contradictions and cross-link shared rules.
2. [x] Use ~300 module lines, ~50 function lines and ~150 React component lines as review prompts. Require a reason to split or retain, not line-count failures.
3. [x] Specify descriptive algorithm names, typed boundaries, narrow SDK adapters and one owner for business policy. Require a concrete second use or testing need before adding abstractions.
4. [x] List rules PR 08 can enforce mechanically versus judgments reviewers must make.
5. [x] Correct dashboard and check descriptions. Pair the import examples with tests/unit/training/test_registry.py so lightweight discovery remains explicit.
6. [x] **Automated:** Check skill links, file paths, front matter and `git diff --check`; confirm the diff contains no runtime changes.
7. [x] **Manual:** Apply the rubric to [SFT](../../../src/gradient_gym/training/sft.py) and [Compute](../../../dashboard/src/features/Compute.tsx). Explain why SFT can stay cohesive while quote management can move.

**Implementation evidence:** Offline `make check` passed (Ruff, formatting, mypy, 57 tests, lock verification; three Transformers deprecation warnings). Parsed 12 skill headers and checked 113 local links across AGENTS.md, skills and these plans. `git diff --check` passed. Documentation only; no browser, training or paid run.

**Review walkthrough:** Compare the Python example with the SFT helpers above: the configuration can be tested independently while construction belongs to the same algorithm. In Compute, trace review → expiry → approval. Its timer and stale-response checks can be tested independently of machine selection. These are review examples, not runtime changes. Human acceptance pending.

**After acceptance:** Keep contributor guidance in the skills; link its index from `docs/handbook/engineering-quality.md` only if useful.
