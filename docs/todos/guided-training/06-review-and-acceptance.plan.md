# Checkpoint 1.2.9 · PR 06 — Review, submission and workflow acceptance

**In progress · implementation authorized.** [Roadmap](../README.md#checkpoint-129--guided-training-workspace) · [Architecture and folder map](../../architecture.md#guided-training-workspace) · [Design system](../dashboard-ui.plan.md#design-system)

After [Compute and private destinations](05-compute-and-storage.plan.md) · Final integration gate

**Final review:** Test the approved recipe rather than draft text. Retain existing pending-attempt recovery and require fresh review after edits.

## Before → after

The current quote contains a weight summary, but users still scroll around to verify the data, identity and optimization settings. Show one final review of the resolved request. Each Edit link returns to its section without retaining permission to submit.

## Final review · illustrative remote quote

```text
✓ Model   ✓ Data   ✓ Training   ✓ Compute   [5 Review]
mbpp-spectrum / SFT · Spectrum 25% · Seed 42                 Draft
Model     Qwen3-0.6B @ c1899de289a0 · selection 98df4ca1     [Edit]
          265,682,944 / 596,049,920 trainable · 44.6%
Data      MBPP teacher traces · assistant only · NLL          [Edit]
          Quick: 16 train groups / 8 validation groups
Training  AdamW · LR 1e-5 · effective batch 16 · 10 updates   [Edit]
Compute   HF Jobs · A100 80 GB · timeout 30 min               [Edit]
Output    example-user/qwen3-0.6b-mbpp-sft-spectrum25 · private
Rate $2.50/h    Timeout estimate $1.25 · not a cap    Expires 21:48
▸ Deployment details    ▸ Resolved YAML
[Back] [Save draft]                     [Submit training job · Paid]

Expired or edited → [Review again]          Submission disabled
Lost response     → [Inspect pending attempt]   No automatic retry
```

## Files and boundaries

Add `features/training/steps/ReviewStep.tsx`. Reuse `compute/{useJobReview.ts,PendingAttempt.tsx,ReviewedWeights.tsx}`, `experiments/{LocalReview.tsx,useExperimentSubmission.ts}`, `jobsTransport.ts` and `profiles.ts`. Preserve CLI/API parity with `pipeline/quotes.py` and `remote_submission.py`. Do not add an approval endpoint, automatic chaining, real runs or retroactive changes to sealed evidence.

## Integrated acceptance matrix

| Fixture | Expected result |
|---|---|
| New local Smoke, full SFT | Synthetic label, no provider call or real optimizer step |
| Existing local Quick, verified parent | Local full continuation with new optimizer; no remote continuation |
| Training-first vs promoted Spectrum | Same pinned recipe and counts; 25% policy is not 25% trainable |
| Matched random, manual and block range | Correct label, ID and budget; no hidden second run |
| HF 0.6B custom vs 1.7B course | Independent training and evaluation eligibility |
| Save, restore, duplicate, change root | Correct lineage, no leaked approvals or destination credentials |
| Changed revision, expired quote, lost submit response | Block stale action, recover pending attempt without redispatch |

## Implementation checklist

- [ ] 1. Render reviewed values from the normalized local plan or validated remote response, never mutable form labels. Show strategy, ID and actual counts for saved masks, full weights for full SFT, effective split limits, cadence, pinned inputs, output, expiry and exposure. Show only verified checks.
- [ ] 2. Add section Edit links with focus return. Invalidate review on edits, root or draft changes and navigation away. Revalidate input identity, price, revision, expiry and budget at dispatch. Drop stale responses; never restore an approval from a draft or history.
- [ ] 3. Use a single explicit stage-specific action: synthetic Smoke, local training, paid probe, paid training or separate paid evaluation. Preserve ambiguous-attempt keys across remounts. Lock duplicate submits and route confirmed IDs to live monitoring.
- [ ] 4. Retire superseded layout glue only after both entry paths work. Keep run detail, event history, loss and resource charts, failed-phase alerts, verified checkpoints and comparison links intact.
- [ ] 5. Exercise the complete matrix above. Record limitations and outstanding human acceptance in the roadmap; update old handbook navigation only after acceptance.

## Verification and handoff

- [ ] **Automated:** Run the matrix with mocked provider and submission spies. Reject malformed quotes, delayed responses, double clicks and expired repricing. Assert unchanged approved request and exactly one fake dispatch after confirmation. Run `make web` and `make check` with synthetic fixtures and mocked provider calls.
- [ ] **Manual:** At desktop and narrow widths, test keyboard-only operation, focus return, dark/light/system themes and reduced motion. Walk both entry paths to Review, edit a seed and confirm a fresh review is required. Do not create Hub resources, download weights or submit real jobs.
- **Open question:** Should review and submit share one action? No for paid stages. Keep explicit confirmation even when every check passes.
- **Evidence:** Not run. Record results and limitations here before requesting acceptance. After acceptance, document review, recovery and the complete walkthrough in `docs/handbook/training-workspace.md`.
