# Training stages: separate configuration, initialization and execution

**In progress · After [Hugging Face Jobs](huggingface-jobs.plan.md), before DPO.** Implementation approved.

## Problem and proposed change

Both workers import `train` directly from `training.sft`. The helper `trainer_for()` builds both the TRL configuration and the trainer, so checking configuration alone requires trainer setup.

Before: each worker selects SFT by importing it and calls `train(path, quick)` (with an explicit CUDA worker flag on HF).
After: both workers use one dispatcher with the resolved recipe, run path and Quick flag in a typed context:

```python
stage = resolve_training_stage(context.recipe.training.method)
result = stage.train(context)
```

Keep `training.method: sft` in the existing nested YAML. The stage name identifies the method; the shared verb keeps workers independent of it. Reserve `SFTTrainer` for TRL.

## Contracts and boundaries

Follow the [registry design](overall-plan.md#7-abstract-classes-and-interchangeable-modules) and [checkpoint architecture](certificate-1-checkpoint-1.architecture.md).

| Under `src/gradient_gym/training/` | Responsibility |
| --- | --- |
| `base.py` | Define `TrainingStage.train(context: RunContext) -> TrainingResult`. Return references to the saved model and performance record, not a live trainer. |
| `registry.py` | Resolve `sft` to an `SFTStage` instance. Reject unsupported methods with the field, value and supported choices before model loading or job submission. |
| `sft.py` | `SFTStage._configure_sft()` returns TRL's `SFTConfig` from recipe, output path, Quick mode and validation availability without loading weights. |
| `sft.py` | `_initialize_sft_trainer()` wires the config, model, tokenizer, datasets and callbacks into TRL's `SFTTrainer` and verifies label parity. |
| `sft.py` | `train()` coordinates seeding, verified inputs, placement and memory checks, batch probe, native `trainer.train()`, update verification and saving. |

Only `train()` is shared. Future `DPOStage` would own `_configure_dpo()` and `_initialize_dpo_trainer()`. Do not add placeholder methods, DPO support, chained stages, new settings or a legacy wrapper. Keep loss validation, device selection and artifact ownership unchanged.

Validate the method before loss compatibility checks, without importing the ML stack. Read the pinned recipe from the prepared run, not the original request. Keep the explicit CUDA worker flag separate from that recipe. Test equivalent training settings with the appropriate provider for each worker.

Open questions: none blocking. Revisit the result contract when a second method needs different outputs.

## Implementation and acceptance

1. [ ] Capture current Quick/full settings and validation on/off behavior in offline tests.
2. [ ] Introduce the typed stage contract and registry. Test unknown methods and imports without model loading or remote calls.
3. [ ] Split SFT configuration from initialization. Test configuration without a trainer and verify callbacks and train/validation label parity with fixtures.
4. [ ] Replace both direct imports with shared dispatch. Test local and simulated HF paths with the same recipe, including failure propagation and unchanged artifact paths.
5. [ ] Run `make check`. Record results and limitations below.
6. [ ] Manually inspect the existing Quick recipe with a stub trainer in both worker paths. Expect one SFT invocation per path, a ten-step cap and evaluation every two steps when validation exists. Try an unsupported method; expect rejection before allocation.

Verification: pending. No paid job needed. Human acceptance: pending. After acceptance, document the stage extension pattern in `docs/handbook/training-stages.md` and link it from the [handbook](../handbook/README.md).
