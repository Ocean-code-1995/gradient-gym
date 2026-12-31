# 1.2.16 · PR 02 — Learning-rate guidance and step-zero validation

**Awaiting acceptance · implemented offline · second of three.** [Roadmap](../README.md#checkpoint-1216--experiment-reliability) · [Architecture](../../architecture.md#experiment-reliability)

## Problem and outcome

Before: the Qwen3-0.6B Spectrum Quick run used 0.001; training loss jumped from 0.627 at step 2 to 2.665 at step 3. With 0.00001 it was 0.635 at step 3. Neither run measured validation before training. This is a reason to warn, not proof of a universally safe learning rate.

After: explain unusually large direct weight updates before launch and measure the starting model on the same held-out validation split. Scope: current SFT, local and Jobs. Independent of PR 01 internals. No automatic tuning, early stopping, benchmark calls, optimizer changes or extra jobs.

## Wireframes (illustrative, not historical baseline values)

```text
Training › Optimization                         Spectrum · direct weights
Learning rate [0.001    ]     Recipe reference 0.00001
⚠ 100× the reference. Large updates can damage pretrained weights.
[Use reference rate]  [Keep 0.001]                        [Why? ▸]

Review · Validation: before training, every 25 updates and at finish
One extra validation pass within this job.              [Edit settings]

Loss         ━ Training   ◆ Validation
  ◆ baseline      ━━━━╲____
                          ◆────◆
  0              25       50   final     Optimizer update
Before training 0.540   Latest 0.370   Change −0.170
```

Without validation: “No validation split · baseline unavailable.” For prior runs: “Not recorded.” Never label the first observed training point as the baseline. Use text as well as color, accessible values and keyboard controls.

## Proposed files and ownership

```text
src/gradient_gym/
  config/learning_rate.py               pure advisory policy
  config/profiles.py                    effective baseline schedule
  training/sft.py                       pre-update evaluation
  execution/contracts.py                validate worker measurements
  artifacts/{events/observation,metrics}.py   sparse measurement projection
  pipeline/quotes.py · cli/ · api/      expose policy and schedule
dashboard/src/
  features/training/steps/{TrainingStep,ReviewStep}.tsx
  features/runs/LossPanel.tsx
  charts/{Loss.tsx,lossSeries.ts}
tests/                                  trainer, receipt and schedule fixtures
```

## Contract and implementation checklist

- [ ] Map resolved strategy, model and optimizer to a versioned advisory in config. Proposed initial rule: supported Qwen3 MBPP AdamW direct-weight recipes (full, Spectrum, matched random and manual selection), warn at ≥10× the 0.00001 reference. Resolve saved policies, not display labels. Do not extrapolate to LoRA, unknown recipes or other optimizers. Reject invalid nonfinite/nonpositive rates separately.
- [ ] Surface the same reason, multiplier, value and reference through Python, CLI, draft and final review. Keep a valid rate by explicit choice; never silently rewrite imported YAML. Changing rate or policy invalidates stale review and acknowledgement. Applying the suggestion updates the recipe and requires fresh cost review. Advisory only; no billing bypass.
- [ ] Version the effective schedule and validate it end to end, including worker packaging, remote import and historical receipts. New validation-enabled runs: exactly one step-zero eval, scheduled checks and one final check if off cadence. Example: 140 updates → 0, 25, 50, 75, 100, 125, 140. Quick → 0, 2, 4, 6, 8, 10. No validation → none. Smoke and older receipts retain their contracts.
- [ ] After gradient and optimizer verification but before the first update, evaluate once using the initialized trainer, same validation rows, collator, masks and precision. Preserve RNG, training mode, gradients, optimizer/scheduler state and ordering. Account for trainer state reset; publish once through the existing event path. Never evaluate benchmark tasks. Measure baseline duration separately and disclose its runtime impact.
- [ ] Require finite `eval_loss` only at step zero, no training loss there, training updates 1…N unchanged. Deduplicate live and final receipt events. Fix truthiness checks that drop zero. Fail clearly on missing required baselines; never fabricate historical points. Chart the separate marker, latest minus baseline and exact measured steps.

## Verification and manual acceptance

Local verification: make check (324 tests) and make web (tests and build) passed. Manual acceptance remains open; no provider, real model or paid run used. Checklists remain the acceptance criteria.

- [ ] Offline: test below/at/above threshold, saved policies, exclusions, edited draft, CLI/API parity. Spy trainer confirms no extra optimizer update, identical seeded sample order and no duplicate final measurement; test missing validation, malformed and legacy receipts, live/reloaded charts and step-zero-only state. Run `make check` and `make web`.
- [ ] Manual: in synthetic drafts compare 0.001 and 0.00001, keep then reset, switch to LoRA, verify warnings and reviewed values. Replay a fixture with baseline, one without validation and an old run. Expect no invented data or launch.

**Decision:** 10× advisory for supported direct-weight recipes; version the baseline schedule separately from historical receipts. After acceptance update [MBPP how-to](../../handbook/mbpp-sft.md). The existing Spectrum run has no step-zero measurement; compare only shared steps and report extra baseline overhead separately.
