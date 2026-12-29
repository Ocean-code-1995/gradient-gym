# Final certificate roadmap · Unit 7

**Draft · planning only.** [Implementation roadmap](../README.md) · [Architecture](../../architecture.md#final-certificate-proposed) · [Course introduction](https://huggingface.co/learn/training-agents-course/en/unit0/introduction) · [Project](https://github.com/huggingface/training-agents-course/blob/main/units/en/unit7/the-project.mdx) · [Certificate rules](https://github.com/huggingface/training-agents-course/blob/main/units/en/unit7/certificate.mdx)

**Certificate goal:** submit our own Qwen/Qwen3.5-2B data-analysis agent that beats the base model on unseen tasks. The existing Qwen3-1.7B MBPP experiment belongs to Fundamentals. Reuse its tooling, never its weights, scores or task protocol.

**Research question:** does Spectrum preserve quality at lower total cost than full supervised fine-tuning, and does it beat random selection at the same trainable budget? A full-SFT winner is a valid certificate candidate. Report negative results. The course allows any lawful method and data; it does not require RL, a training provider, a leaderboard entry or a particular tracker.

```mermaid
flowchart TD
    A["01 Model and tasks"] --> B["02 Evaluate base on development tasks"]
    B --> C["03 Generate and grade teacher traces"]
    C --> D["04 Full SFT and reload"]
    D --> E["05 Spectrum and random controls"]
    D --> F["06 Compare on development data"]
    E --> F
    F -->|Freeze one candidate| G["07 Official public comparison"]
    F -.->|Optional before public evaluation| P["06.1 SFT attempts and offline DPO"]
    P -->|Compare child against unchanged parent| F
    G -->|Eligible and approved| H["Public Hub repo and hidden grading"]
    F -.->|SFT inadequate and separately approved| I["08 Optional GRPO"]
    I --> F
```

## Build order

Each plan owns its implementation and acceptance checklist. Start at FC-01. The certificate can proceed from FC-04 to FC-06 if selective training is blocked; that does not complete the research comparison.

| Plan | Exit evidence |
|---|---|
| [FC-01 · Model and tasks](01-model-and-tasks.plan.md) | Pinned model and disjoint, reproducible development split |
| [FC-02 · Agent evaluation](02-agent-evaluation.plan.md) | Replayable baseline with official tool semantics |
| [FC-03 · Teacher traces](03-teacher-traces.plan.md) | Success-only demonstrations, permitted private failures and pilot cost |
| [FC-04 · Full SFT](04-full-sft.plan.md) | Reloaded full model with a development score |
| [FC-05 · Selective SFT](05-selective-sft.plan.md) | Audited Spectrum and matched random runs |
| [FC-06 · Comparison](06-comparison.plan.md) | Decision report and frozen candidate |
| [FC-06.1 · Optional preference generation and DPO](06.1-preference-dpo.plan.md) | Pair yield and cost decision; if trained, child versus SFT parent on development tasks |
| [FC-07 · Submission](07-submission.plan.md) | Public paired log, checked export and official result |
| [FC-08 · Optional fallback](08-grpo-fallback.plan.md) | Separately approved RL experiment only if needed |

**Optional DPO decision:** Before FC-07, test whether preference optimization adds value beyond the selected SFT checkpoint. Sample new attempts on training tasks only. Skip training if reliable pairs are scarce or too expensive. If approved, compare the child, unchanged parent and base through FC-06; add a compute-matched continued-SFT control when feasible. Freeze one candidate before public evaluation. Neither DPO nor GRPO blocks direct SFT submission.

## Keep measurement separate from tuning

| Stage | Data | Decision |
|---|---|---|
| Development | Grouped training split, nominal 90/10 | Train on one side; tune and compare on the other. |
| Public qualification | 61 verified tasks × 8 attempts × 2 models = 976 | Official evaluation only. Report gain ≥0.03 to submit. Aim for +0.07 with positive lower bound as internal margin, not a rule. |
| Hidden grading | 101 new tasks × 4 attempts × 2 models = 808 | Gain ≥0.03 **and** lower 95% bound >0. Only the Space certifies a pass. |

No memorized answers. Do not use public or hidden results to tune settings. A failed qualification is a stop for review, not an automatic retry. Check the linked rules and pin upstream revisions before implementation and again before submission.

## Shared checks and approvals

Use synthetic fixtures first. Record resolved recipe, model/tokenizer, code and dependency revisions, environment, prompts, tool schemas, seeds, split and artifact fingerprints. Run `make check` for Python and `make web` for dashboard changes. Keep existing MBPP tests and saved-run replay working. Each plan needs implementation approval, verification evidence and human acceptance before handbook conversion.

Paid jobs, teacher API calls, publication and submission require separate explicit approval. Quote each attempt with hardware, timeout, storage and likely cost; never present an estimate as a cap. Course examples: ~$1.25 for the two-model public evaluation, ~$7 for async GRPO, hidden grading course-funded. The ~$1.70 OpenCode example is **not** a quote for our data generation or SFT. Estimate those from pilots. No automatic promotion, spending or retries.
