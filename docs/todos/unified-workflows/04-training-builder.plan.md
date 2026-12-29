# Checkpoint 1.2.6 · PR 04 — One capability-driven training builder

**Implementation · [PR #47](https://github.com/Ocean-code-1995/gradient-gym/pull/47) · manual acceptance pending.** [Roadmap](../README.md#checkpoint-126--unified-experiment-workflows) · [Architecture](../../architecture.md#unified-experiment-workflows) · [UI conventions](../dashboard-ui.plan.md#design-system)

Previous: [Named selections and Spectrum handoff](03-named-selections.plan.md) · Next: [Checkpoint catalog, destinations and lineage](05-checkpoints-and-lineage.plan.md)

## Problem and outcome

Before: the MBPP form mixes provider selection, SFT defaults and launch controls. After: one collapsible, single-page builder accepts a model, selection, dataset, checkpoint or duplicated run. Only compatible settings appear; entry points prefill the same draft.

## Builder · illustrative, not a runnable quote

```text
New training run · Draft                       Sticky summary
From Spectrum · Promote to training            No job submitted
[Change selection] [Back to analysis]
01 Experiment                                  Quick · SFT
   [MBPP Parameter Efficiency ▾] [+ Create]    Qwen3-1.7B @ 70d244…
   [SFT · Spectrum 25% · Seed 42]             663.5M / 1.72B
   Tags [spectrum] [mbpp] [quick] Seed [42]    38.6% trainable

02 Model and method                            [Inspect selection]
   Starting model  [Qwen3-1.7B ▾]
   Training method [Supervised Fine-Tuning ▾]
   Weight updates  [Selective fine-tuning ▾]
   Selection       [Spectrum Top 25% + Embeddings ▾]

03 Training data
   Dataset [MBPP Teacher Traces ▾]             [Inspect dataset]
   Split [Grouped by task ID ▾]  Train [90%] Validation [10%]

04 Optimization
   Loss [Negative log-likelihood ▾]    Supervision [Assistant only ▾]
   Optimizer [AdamW ▾]    Learning rate [0.00001]
   Microbatch [1]         Accumulation [16]
   ▸ Advanced settings and YAML

05 Compute
   Provider [Hugging Face Jobs ▾]  Hardware [A100 · 80 GB ▾]
   Timeout [30 minutes]            Budget [3 USD]

06 Output
   Checkpoint name [qwen3-mbpp-spectrum-25-s42]
   Destination [Private Hugging Face repository ▾]
   Basti-1995/qwen3-mbpp-spectrum-25-s42

[Save draft]       [Export YAML]                  [Review training →]
```

```text
Review training · illustrative HF Jobs confirmation
SFT · Spectrum 25% · Seed 42     Qwen3-1.7B @ 70d244cc86cc…
Hardware, timeout, private output and current cost estimate
[Edit configuration]             [Submit training job · paid]
```

**Promote to training → Configure training → Review training → Submit training job.** Only the final explicit confirmation dispatches. Keep the paid qualifier for HF Jobs and the existing separate probe and evaluation approvals. Local review has its own clearly labeled local action.

PR 05 supplies checkpoint naming, PR 06 durable drafts. Until then keep the current destination controls and in-memory draft. Use one scrollable page, not six blocking wizard steps.

```text
Changing the model will remove this selection because it
belongs to a different revision.       [Cancel] [Change model]
```

## Method-specific settings

```text
SFT · current scope
Dataset [Conversation traces ▾]   Loss [NLL ▾]   Supervision [Assistant only ▾]

DPO · future example, disabled
Starting model  [Qwen3-MBPP-Spectrum-SFT ▾]
Preference data [MBPP Preference Pairs ▾]
Reference       [Starting checkpoint ▾]    Objective [Sigmoid DPO ▾]   Beta [0.1]
Required: chosen and rejected responses; compatible frozen reference

GRPO · future example, disabled
Starting model  [Qwen3-MBPP-SFT ▾]         Prompts [MBPP Training Prompts ▾]
Reward          [Unit test reward ▾]       Generations [8]
Temperature     [0.8]                      KL coefficient [method default]
▸ Generation settings     ▸ Reward configuration
```

| Decision | Current | Future examples, subject to validation |
|---|---|---|
| Training method | SFT | DPO, GRPO |
| Adaptation | Direct weight updates | LoRA, QLoRA |
| Trainable scope | Full or saved Spectrum, random, block range, custom | Adapter targets where supported |
| Objective | TRL NLL, assistant-only | Method-compatible objectives |

SFT + full, Spectrum or matched random are current examples. SFT + LoRA, DPO + full/Spectrum/LoRA and GRPO + Spectrum/LoRA are **not** executable combinations here. “Selective” is a UI choice for a saved scope, not a new method or loss.

```mermaid
flowchart LR
  Mask[Promote to training] --> Draft[Prefilled draft only]
  Entry[Model, data or checkpoint] --> Draft
  Draft --> Rules[Python capabilities and validation]
  Rules --> Form[Applicable fields and reasons]
  Form --> Draft
  Rules --> Review[Effective recipe and profile]
  Review --> Confirm[Submit training job after explicit confirmation]
```

## Ownership and boundaries

Project support from [method registry](../../../src/gradient_gym/training/registry.py), loss rules, data pipeline, selection validation and provider constraints via pipeline/. Return supported choices and actionable reasons. Parse at the TypeScript boundary. Do not create a second Python registry, generic form language, new algorithm, dataset ingestion service or provider. Keep the [existing draft hook](../../../dashboard/src/features/experiments/useExperimentDraft.ts) separate from cost approval.

## Implementation and acceptance

- [ ] Expose a versioned capability response and normalized effective preview. Revalidate in Python on review and submission. CLI and UI must reject the same invalid combinations.
- [ ] Build reusable sections with typed controls and ⓘ explanations. Keep unsupported fields out of payloads. Explain locked course defaults and unavailable methods. Surface the actual Quick schedule, split and seed overrides.
- [ ] Resolve promoted selection IDs through the backend. Populate starting model, immutable revision, selective scope and exact named mask. Show provenance and leave other settings editable. Do not request a quote, start downloads or carry over approvals on entry.
- [ ] If local weights disappear, preserve the draft, block dependent local actions and offer explicit re-download of the pinned revision. Check remote eligibility independently. Revalidate at review and dispatch; never fall back to another revision.
- [ ] Prefill from each entry point. Reject incompatible mask/model changes or explicitly clear after confirmation. Reconcile provider restrictions, dataset schema, loss targets and output. Never silently switch a remote draft to local or vice versa.
- [ ] Support two-way YAML validation, preserve invalid edits, invalidate approvals on input changes and discard stale previews. Keep the sticky summary accessible and stack it on mobile.
- [ ] **Automated:** Run make check and make web. Test provider switching, mismatched revisions, unsupported methods, malformed capabilities, YAML round trips, stale responses and equivalent CLI/API previews. Assert no training from navigation or review.
- [ ] **Automated:** Test promotion, Back, refresh, missing local files and double clicks with mocked providers. Expect zero dispatch through review, one dispatch after valid confirmation and none after quote invalidation.
- [ ] **Manual:** Promote a named mask, check model, revision, budget and draft status, change the model, cancel and confirm separately. Expect the selection retained on cancel and visibly cleared on confirm. Inspect a data-first draft, verify grouped split and effective steps; stop at mock review.

**Open question:** How prominently should unsupported methods appear? Default to a short explanation outside active controls, not selectable placeholders.

**Evidence:** Offline `make check` and `make web` passed. Effective batch and schedule preview. The available method remains SFT. Unchecked items are acceptance criteria, not claims of coverage. No paid work or publication. After explicit acceptance: `docs/handbook/training-builder.md`.
