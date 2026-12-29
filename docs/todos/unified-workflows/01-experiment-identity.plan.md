# Checkpoint 1.2.6 · PR 01 — Experiment and run identity across providers

**Implementation · [PR #44](https://github.com/Ocean-code-1995/gradient-gym/pull/44) · manual acceptance pending.** [Roadmap](../README.md#checkpoint-126--unified-experiment-workflows) · [Architecture](../../architecture.md#unified-experiment-workflows) · [UI conventions](../dashboard-ui.plan.md#design-system)

Starting point: [selective training](../selective-training/quick-review.md) · Next: [Model library and Hub acquisition](02-model-library.plan.md)

## Problem and outcome

[Storage](../../../dashboard/src/features/Storage.tsx) currently owns naming, tags and seed. [ExperimentSetup](../../../dashboard/src/features/experiments/ExperimentSetup.tsx) hides it for HF Jobs. Before: a remote run appears as “training · mbpp-full-sft” unless the user edits YAML. After: choose the research question once, name each execution and see both in review and history.

## Identity panel · illustrative

```text
01  Experiment                                      ⓘ
Experiment   [ MBPP Parameter Efficiency        ▾ ] [+ Create experiment]
Run name     [ SFT · Spectrum 25% · Seed 42       ] [Use suggestion]
Tags         [ spectrum × ] [ mbpp × ] [ quick × ] [+]
Seed         [ 42 ]

Review · Quick · HF Jobs
MBPP Parameter Efficiency / SFT · Spectrum 25% · Seed 42
Training seed 42 · split seed 42 · control seed —    [Edit]
```

```mermaid
flowchart LR
  Form --> Draft
  YAML --> Draft
  Draft --> Validate[Resolve recipe and profile]
  Validate --> Local[Local review]
  Validate --> Remote[Remote cost review]
  Local --> Writer[ExperimentWriter after approval]
  Remote --> Writer
  Writer --> History
```

## Contract and scope

Keep the existing recipe fields. Example fragment, not a standalone training command:

```yaml
experiment:
  name: MBPP Parameter Efficiency
  run_name: SFT · Spectrum 25% · Seed 42
  tags: [spectrum, mbpp, quick]
  seed: 42
```

An experiment groups runs within an output root. IDs from [ExperimentWriter](../../../src/gradient_gym/artifacts/writer.py) identify groups and executions; labels are not keys. Creating a group in the draft does not reserve a run. Keep the existing slug collision check and action fallback for omitted run names. Repeated run labels are valid; show short IDs. Output checkpoint name and repository belong to PR 05, not this panel. No rewriting historical manifests or moving directories.

## Implementation and acceptance

- [ ] Extract shared identity fields above provider-specific controls. Keep retention in Storage. Populate existing groups from root-scoped history; let users enter a new name.
- [ ] Suggest labels from method, selection and seed. Stop regenerating on manual edits. Preserve explicit labels through provider, profile and low-memory preset changes. Distinguish a base model from a full-SFT run.
- [ ] Use the same normalized recipe for form, YAML, CLI, quotes and submissions. Validate names, tags, seed, unsafe paths and slug collisions before review; recheck during reservation. Never propagate training seed edits into the split or random selector implicitly.
- [ ] Show group, run, tags, seed and short ID where available in review, detail and Explorer. Edits invalidate stale approvals. Preserve evaluation links and distinguish child actions.
- [ ] **Automated:** Extend setup, quote and submission fixtures for both providers, YAML round trips, manual overrides, colliding slugs, repeated names and late responses. Run make check and make web.
- [ ] **Manual:** Name a local draft, switch to a mocked HF provider, edit seed, then switch back. Expect unchanged manual name, identical identity fields and expired review. A synthetic submission appears under the intended group with its own ID.

**Open question:** Should a new draft remember the last experiment? Default to an explicit choice when entering from outside an experiment.

**Evidence:** Offline `make check` and `make web` passed. Shared experiment and run fields across execution providers. Unchecked items are acceptance criteria, not claims of coverage. No paid work or publication. After explicit acceptance: `docs/handbook/experiment-identity.md`.
