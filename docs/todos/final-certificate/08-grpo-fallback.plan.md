# FC-08 · Optional GRPO fallback

**Draft · conditional** · [Roadmap and shared checks](README.md) · [Architecture](../../architecture.md#final-certificate-proposed)

If controlled SFT still fails on development tasks, propose one episode-level RL experiment. A weak score never launches a paid job.

```mermaid
flowchart LR
    A["Development failure analysis"] --> B{"Explicit approval?"}
    B -->|No| C["Stop"]
    B -->|Yes| D["Bounded GRPO pilot"]
    D --> E["Return to FC-06"]
```

## Contract and limits

[Unit 5 episode GRPO](https://github.com/huggingface/training-agents-course/blob/main/scripts/unit5/train_grpo_data.py) and [Unit 6 async GRPO](https://github.com/huggingface/training-agents-course/blob/main/scripts/unit6/train_async_grpo_data.py) are alternatives, not required deliverables. Course async calibration used all 885 tasks; our development holdout must remain untouched. No generic RL framework.

## Implementation and acceptance

- [ ] Separate tool mismatch, insufficient demonstrations and reward failures. Document why further SFT is unlikely to help and seek new scope approval.
- [ ] Choose one script and starting revision, pin reward, rollout group size, seeds, dependencies and split. Verify isolated execution. Reject contamination or unsupported hardware.
- [ ] Quote pilot and full costs separately. Set runtime budget below timeout for saving. Monitor valid submissions, reward variation, truncation and cost; stop on predefined failure criteria.
- [ ] Reload private weights and return to FC-06 under the same development protocol. Keep public qualification and release gates unchanged.
- [ ] Offline tests: missing approval, wrong split, constant reward, timeout reserve and failed reload.
- [ ] Manual review: simulate a weak candidate. Expect a recommendation only, no dispatch. If SFT succeeds leave this plan dormant.

**Evidence:** Not run. Record commands, results, limitations and explicit acceptance separately. After acceptance: `docs/handbook/final-certificate/grpo-fallback.md`.
