# Training methods: separate configuration, initialization and execution

**Merged in #4 · Awaiting acceptance · After [Hugging Face Jobs](huggingface-jobs.plan.md), before DPO.** Implementation approved.

## Problem and proposed change

Previously both workers imported `train` directly from `training.sft`. The helper `trainer_for()` built both the TRL configuration and the trainer, so checking configuration alone required trainer setup.

Before: each worker selects SFT by importing it and calls `train(path, quick)` (with an explicit CUDA worker flag on HF).
After: both workers use one dispatcher with the resolved recipe, run path and Quick flag in a typed context:

```python
method = resolve_training_method(context.recipe.training.method)
result = method.train(context)
```

Keep `training.method: sft` in the existing nested YAML. The class names the algorithm; a pipeline stage identifies where it runs. Reserve `SFTTrainer` for TRL.

## Contracts and boundaries

Follow the [registry design](overall-plan.md#7-abstract-classes-and-interchangeable-modules) and [checkpoint architecture](certificate-1-checkpoint-1.architecture.md).

| Under `src/gradient_gym/training/` | Responsibility |
| --- | --- |
| `base.py` | Define `TrainingMethod.train(context: RunContext) -> TrainingResult`. Return references to the saved model and performance record, not a live trainer. |
| `registry.py` | Resolve `sft` to a `SupervisedFineTuning` instance. Reject unsupported methods with the field, value and supported choices before model loading or job submission. |
| `sft.py` | `SupervisedFineTuning._configure_sft()` returns TRL's `SFTConfig` from recipe, output path, Quick mode and validation availability without loading weights. |
| `sft.py` | `_initialize_sft_trainer()` wires the config, model, tokenizer, datasets and callbacks into TRL's `SFTTrainer` and verifies label parity. |
| `sft.py` | `train()` coordinates seeding, verified inputs, placement and memory checks, batch probe, native `trainer.train()`, update verification and saving. |

Only `train()` is shared. Future `DirectPreferenceOptimization` would own `_configure_dpo()` and `_initialize_dpo_trainer()`. Do not add placeholder methods, DPO support, chained stages, new settings or a legacy wrapper. Keep loss validation, device selection and artifact ownership unchanged.

Validate the method before loss compatibility checks, without importing the ML stack. Read the pinned recipe from the prepared run, not the original request. Keep the explicit CUDA worker flag separate from that recipe. Test equivalent training settings with the appropriate provider for each worker.

Open questions: none blocking. Revisit the result contract when a second method needs different outputs.

## Implementation and acceptance

1. [x] Capture current Quick/full settings and validation on/off behavior in offline tests.
2. [x] Introduce the typed method contract and registry. Test unknown methods and imports without model loading or remote calls.
3. [x] Split SFT configuration from initialization. Test configuration without a trainer and verify callbacks and train/validation label parity with fixtures.
4. [x] Replace both direct imports with shared dispatch. Test local and simulated HF paths with the same recipe, including failure propagation and unchanged artifact paths.
5. [x] Run `make check`. Record results and limitations below.
6. [x] Manually inspect the existing Quick recipe with a stub trainer in both worker paths. Expect one SFT invocation per path, a ten-step cap and evaluation every two steps when validation exists. Try an unsupported method; expect rejection before allocation.

## Verification

- `HF_HUB_OFFLINE=1 UV_OFFLINE=1 make check`: 57 tests passed, including native TRL configuration checks before and after extraction. Lint, formatting, typing and lock checks passed. Transformers warns that the existing gradient checkpointing option is deprecated; its behavior was intentionally preserved.
- Reproduce the worker walkthrough with `HF_HUB_OFFLINE=1 UV_OFFLINE=1 uv run --no-sync pytest -v tests/integration/test_hf_worker.py tests/unit/training/test_registry.py`. All nine cases passed. Both Quick paths invoked the stub once, with ten steps and validation every two steps. Separate same-step metrics, including zero validation loss, reached the event history. Invalid labels prevented optimization; unknown methods failed before provider access.
- Synthetic traces, a tiny CPU layer, mocked trainer, devices and Hub. No live GPU, Hub submission or real model training.

Human acceptance: pending. After acceptance, document the method extension pattern in `docs/handbook/training-methods.md` and link it from the [handbook](../handbook/README.md).
