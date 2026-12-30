# 1.2.15 · PR 05 — Model-aware analysis, replay and links

**In progress** · Draft approved for implementation as part of this series. [Roadmap](../README.md#checkpoint-1215--unified-evaluation) · [Architecture](../../architecture.md#unified-evaluation) · Depends on PR 04.

## Outcome

Today a successful custom Spectrum run has no course evaluation action. After this series, compare its pinned Qwen3-0.6B checkpoint with the matching base without retraining. Allow independent model choices and reverse direction. Keep official 1.7B scoring separate. This PR owns model-aware analysis, replay and links. No new training methods, certificate claims or paid acceptance jobs.

## Illustrative flow and wireframe

```text
Evaluations [+ New]  MBPP · Reference · Candidate · Gain · Status [View →]
Qwen3-0.6B · Base vs Qwen3-0.6B · SFT · Spectrum 25%
[Overview] [Statistics] [Tasks] [Reliability] [Configuration]
Score bars | gain ●── whiskers | zero and practical threshold
Improved / tied / regressed | paired draws | subset robustness | export
```

## Proposed file ownership

dashboard/src/features/evaluation/ · features/contrasts/ · features/Checkpoints.tsx · pipeline/history.py

## Implementation and acceptance

- [ ] Reuse shared identities in Training, Checkpoints, Evaluation and Compare. Link evaluations to training by IDs including swapped roles. Preserve earlier course and local results.
- [ ] Keep reference → candidate orientation, relative gain, paired interval, sign/permutation tests, bootstrap distribution, task details, subset stability, generation and reliability metrics, settings and exports when supported. Never invent missing attempts or tool metrics.
- [ ] Test historic aggregate limitations, paired replay, reversed roles, missing data and exploratory warnings. Inspect links and sign convention without dispatch.
- [ ] Run make check and make web offline; record limitations separately. Manual acceptance: follow the example above with fixtures, verify the shown outcome and no paid dispatch.

No blocking design questions. Evidence pending. After explicit acceptance, extend the [dashboard guide](../../handbook/mbpp-sft.md).
