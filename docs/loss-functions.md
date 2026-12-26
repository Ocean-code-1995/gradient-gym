# Loss functions and compatibility

[Architecture](architecture.md#loss-functions) · [Checkpoint 1](todos/certificate-1-checkpoint-1.plan.md) · [Roadmap](todos/README.md)

Design specification. The examples define planned behavior. The first release starts with native SFT negative log-likelihood (NLL). Other objectives become available as their integrations pass the checks below.

## Selecting a loss

Use the same recipe for validation, inspection and training. Choose an implementation with the pair `(provider, name)`. The target policy selects which predictions count. Parameter selection controls which weights can change.

```yaml
training:
  method: sft
  loss:
    provider: trl
    name: nll
    targets: assistant_only
```

The adapter maps this to `SFTConfig(loss_type="nll", assistant_only_loss=True)`. For ordinary hard token targets, NLL on log probabilities equals cross-entropy on logits. Keep the native trainer as the reference. Record the resolved configuration and exact TRL version.

For a custom experiment, replace the training section with the following.

```yaml
training:
  method: sft
  loss:
    provider: custom
    name: weighted_cross_entropy
    targets: assistant_only
    parameters:
      assistant_weight: 1.0
      tool_call_weight: 2.0
      tool_argument_weight: 1.5
```

Assign each token one weight. Tool arguments take precedence over tool-call syntax, then ordinary assistant text. Ignored targets always contribute zero. Inspect span boundaries after tokenization. Reject ambiguous alignment before training.

## Compatibility matrix

These are planned integrations. The registry should list only implementations supported by the installed, tested backend version.

| Method | Provider | Name | Required inputs |
|---|---|---|---|
| SFT | trl | `nll`, later `dft` | Causal language model and supervised labels |
| SFT | custom | `cross_entropy` | Logits and unshifted labels |
| SFT | custom | `weighted_cross_entropy` | Same plus aligned token weights |
| DPO | trl | `sigmoid`, later `hinge` or `ipo` | Paired completions and policy/reference log probabilities for the standard reference-based setup |
| Distillation | custom | proposed `forward_kl`, `reverse_kl`, `jsd` | Aligned teacher and student distributions |

For DPO the trainer computes log probabilities from the paired data and models or uses precomputed reference scores. Raw dataset rows need no policy logits. Restrict assistant-only token masking to compatible SFT stages. Check the [SFT API](https://huggingface.co/docs/trl/en/sft_trainer) and [DPO API](https://huggingface.co/docs/trl/en/dpo_trainer) when changing TRL versions.

## Registry and factory

- `config/models/loss.py` defines strict Pydantic models with unknown fields forbidden. Use per-objective parameter schemas. Reject nonfinite or negative weights.
- `losses/registry.py` maps each provider/name pair to supported methods, target policies, parameter schema, required inputs, reduction and factory. Derive CLI listings and suggestions from this map.
- `losses/factory.py` resolves names from the registry. Native entries configure the trainer. Custom entries build a Python callable and select the corresponding trainer adapter. Never import arbitrary paths from YAML.
- `training/sft.py` owns trainer integration. For custom SFT, override `SFTTrainer.compute_loss`, preserve the trainer return contract, and keep token weights through collation without passing them to the model. Test the pinned version’s accumulation and distributed behavior.

Illustrative Pydantic model validator inside a training configuration with typed `method` and `loss` fields:

```python
from pydantic import model_validator

@model_validator(mode="after")
def check_loss(self):
    key = (self.loss.provider, self.loss.name)
    spec = LOSS_REGISTRY.get(key)
    if spec is None:
        raise ValueError(f"Unknown loss {key}")
    if self.method not in spec.methods:
        raise ValueError(f"{key} is incompatible with {self.method}")
    spec.validate_options(self.loss)
    return self
```

## Validation stages

1. **Configuration.** Before loading data, check the provider, name, method, target policy, options and backend version. Reject unsupported requests without silently substituting a default.
2. **Preparation.** Verify the fields that preprocessing supplies. Check actual assistant masks, aligned weights and positive supervised weight. Reject incomplete preference pairs. Inspect all examples even if the terminal shows only a sample.
3. **Dry run.** Run one forward and backward pass on a small batch. Verify dimensions, finite loss and gradients on expected trainable modules. Clear gradients and exit without an optimizer update or checkpoint write.

The CLI should print errors to stderr and exit nonzero. Return the same structured code, field path, rejected value, explanation and suggestions to the dashboard. For example:

```text
ERROR LOSS_METHOD_MISMATCH · training.loss.name
Received trl/sigmoid for sft.
Sigmoid DPO needs chosen and rejected completions.
For supervised traces use provider=trl and name=nll.
Training stopped before model loading.
```

```text
ERROR LOSS_INPUT_MISSING · token_weights
custom/weighted_cross_entropy needs one weight per token.
Enable span weighting in preparation or select trl/nll.
```

## Mathematical reference

For target token $x_t$, let $m_t$ be 1 for a supervised prediction and 0 otherwise. Let $w_t$ be its nonnegative weight. With every weight equal to one, this reduces to standard masked cross-entropy.

$$
L = -\frac{\sum_t m_t w_t \log p_\theta(x_t \mid x_{<t})}
{\sum_t m_t w_t}
$$

The following PyTorch reference expects logits shaped `[batch, length, vocabulary]` and unshifted labels and optional weights shaped `[batch, length]`. It shifts once and returns two sums for the trainer to normalize.

```python
import torch
import torch.nn.functional as F

def token_loss_sums(logits, labels, weights=None):
    y = labels[:, 1:]
    scores = logits[:, :-1, :].float().transpose(1, 2)
    ce = F.cross_entropy(scores, y, ignore_index=-100, reduction="none")
    w = torch.ones_like(ce) if weights is None else weights[:, 1:].float()
    w = w.masked_fill(y == -100, 0)
    return (ce * w).sum(), w.sum()
```

Normalize by total active weight across the effective batch, accounting for accumulation and distributed gradient averaging. Reject zero total weight. Averaging independent microbatch means biases batches with unequal target counts.

## Verification and experiments

- Compare native and custom cross-entropy on identical logits and masks. Check both scalar losses and gradients within dtype-specific tolerance. Confirm unit weights reproduce the unweighted result.
- Test ignored padding, a missing shift, all-masked targets, unequal microbatches and invalid weights. Compare accumulated gradients with a single concatenated batch.
- Verify `gradient-gym train configs/experiments/mbpp-sft.yaml --dry-run` leaves parameters unchanged.
- First isolate module selection with native NLL fixed across full SFT, LoRA, Spectrum and matched random controls. Then compare native versus tool-weighted loss separately under full SFT and Spectrum. Keep the same splits and report downstream task success, tool errors, memory and time. Treat native/custom parity as an implementation check.
