# Checkpoint 1.2.9 · PR 05 — Compute and private destinations

**In progress · implementation authorized.** [Roadmap](../README.md#checkpoint-129--guided-training-workspace) · [Architecture and folder map](../../architecture.md#guided-training-workspace) · [Design system](../dashboard-ui.plan.md#design-system)

After [Training settings and draft actions](04-settings-and-drafts.plan.md) → [Review, submission and workflow acceptance](06-review-and-acceptance.plan.md)

**Final review:** Keep the approval hook outside provider controls. No implicit cost review when the Training workspace opens.

## Before → after

Provider selection currently appears near the beginning, but GPU and repository controls are much farther down. Group them in Compute. A Spectrum draft should switch from Local to HF Jobs without changing model, mask or optimizer.

## Compute and storage · illustrative, not live inventory

```text
✓ Model   ✓ Data   ✓ Training   [4 Compute]   5 Review
[Local · detected device] [Hugging Face Jobs ✓]       [Refresh GPUs]
Account example-user · credits $14.39 · observed 21:36

GPU              VRAM       Rate       Status
○ L4             24 GB      $0.80/h    Below training minimum
● A100           80 GB      $2.50/h    Available · fit not verified
Timeout [30 min]     Max timeout estimate [$3.00] ⓘ  Not a billing cap

Private model destination                            [Check credentials]
Coordinator verified · Writer verified · Identity only
[Create new private] [Use existing ✓]
[example-user/qwen3-0.6b-mbpp-sft-spectrum25]        [Check access]
✓ Private, empty and writable at last check
[Review 5 min probe]   [Save draft]      [Back] [Review training cost →]

Create private repository? example-user/new-output
Persistent Hub change · no training job              [Cancel] [Create private repository]
```

## Files and boundaries

Compose `features/training/steps/ComputeStep.tsx` from `Compute.tsx`, `Storage.tsx`, `compute/{Destination,CreateRepository,ReviewedWeights}.tsx` and `jobsTransport.ts`. Keep the existing review hook above steps 4–5. Follow [credential setup](../../handbook/huggingface-credentials.md). No new provider, memory estimator, browser token store or automated provisioning.

## Implementation checklist

- [ ] 1. Show local device selection, GPU requirement, unavailable-device reasons and storage. Never silently fall back to CPU. Keep Smoke local; explain and confirm any necessary profile or destination reset when switching provider.
- [ ] 2. Preserve compatible fields. Invalidate stale approvals, not the selection. Route local JSONL, unsupported parent or protocol issues to the owning step. Do not treat unsupported course evaluation as failed custom training.
- [ ] 3. Render provider stock, freshness, VRAM, price, credits, timeout and budget using existing live checks and rate formatting. Backend owns eligibility; retain the current 40 GB HF training minimum. Unknown is not zero or guaranteed fit.
- [ ] 4. Default an unset HF destination to new; restore a saved ID as existing. Preserve manual overrides, discovery and restricted-writer entry. Distinguish identities from access. Verify exact owner, privacy, empty contents, revision and writer permission.
- [ ] 5. Keep the session-bound private creation review independent. Focus Cancel, allow Escape, reject stale replies and duplicate clicks. On uncertain creation retain the exact ID for Check access; never auto-retry. Recheck at review and dispatch.
- [ ] 6. Keep five-minute probe, training and optional evaluation separate. Never submit on provider selection, destination creation, draft save or Next. Keep the current review UI usable until PR 06.

## Verification and handoff

- [ ] **Automated:** Mock stale inventory, no credits, unavailable GPU, provider switch, two credential roles, restricted discovery, creation denied, ambiguous write and access recovery. Assert zero jobs before confirmation. Run `make web` and `make check` with synthetic fixtures and mocked provider calls.
- [ ] **Manual:** With fake offers and a saved Spectrum selection switch providers twice. Verify the ID, price and reset explanation. Cancel creation, simulate a lost reply and verify the existing destination without another write. Do not create Hub resources, download weights or submit real jobs.
- **Open question:** Should fit be model-specific? Defer estimator design; show the actual backend restriction today.
- **Evidence:** Not run. Record results and limitations here before requesting acceptance. After acceptance, document hardware and storage decisions in `docs/handbook/training-workspace.md`.
