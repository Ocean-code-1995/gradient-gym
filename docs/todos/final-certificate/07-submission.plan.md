# FC-07 · Qualification and certificate submission

**Draft** · [Roadmap and shared checks](README.md) · [Architecture](../../architecture.md#final-certificate-proposed)

A private development winner is not a certificate. Turn its exact weights into a checked public submission and record the independent result.

```mermaid
flowchart LR
    A["Frozen weights"] --> B["Private paired public-task run"]
    B --> C{"Gain at least 0.03?"}
    C -->|No| D["Stop"]
    C -->|Yes| E["Approve publication and submission"]
    E --> F["Hidden grading receipt"]
```

## Contract and limits

Follow the [certificate rules](https://github.com/huggingface/training-agents-course/blob/main/units/en/unit7/certificate.mdx) and [Final Space](https://huggingface.co/spaces/training-agents-course/final-certificate). Recheck current rules and numeric limits before use. Leaderboard opt-in is separate. No automatic publication or submission.

Official argument order for [evaluate_data.py](https://github.com/huggingface/training-agents-course/blob/main/scripts/unit5/evaluate_data.py), with the candidate mounted read-only and no aliases:

```text
--models Qwen/Qwen3.5-2B /models/mine --num-samples 8
```

The hidden job uses the base template, tokenizer and config, not custom generation settings. Its 101 unseen tasks (9 easy, 49 medium, 43 hard) run four times per model. Mean reward includes crashed or unanswered runs as zero. Under 95% gradable for either model is an evaluation error. Prohibited sandbox access scores zero and more than four such runs fail the model.

## Implementation and acceptance

- [ ] Check original, nonduplicate Qwen3_5ForConditionalGeneration weights, root config.json and model*.safetensors, ≤12 GB. Reject adapter-only exports, secrets, executable or unsafe files. Omit training_args.bin even where allowed.
- [ ] With approval run the pinned Unit 5 script on 61 eval_verified tasks in one job. Preserve the original [compare] line, full log privately, model hashes and cost. Block gain below 0.03. Flag a CI crossing zero or gain below the internal target for review.
- [ ] After separate approval make the user-owned repo public and ungated. Verify commit and hashes again. Keep it accessible through grading. Submit the repo ID and original line only on authorization.
- [ ] Enforce one pending submission, two evaluations per rolling 24 hours, no repeated commit or weights. Rejections before grading and provider errors do not consume attempts. Reconcile status before any retry.
- [ ] Capture adjudicated scores, interval, graded counts and receipt. Pass requires hidden gain ≥0.03 and lower 95% bound strictly positive. Retrieve the certificate and verification ID only after passing.
- [ ] Offline tests: wrong model order, unsafe files, changed hashes, duplicate weights, quota boundaries, gain exactly 0.03 and lower endpoint exactly zero.
- [ ] Manual review: dry-run a synthetic package; expect no Hub writes. A public gain of 0.04 qualifies, but hidden gain 0.04 with lower bound 0 fails. Keep real certification pending until official evidence.

**Evidence:** Not run. Record commands, results, limitations and explicit acceptance separately. After acceptance: `docs/handbook/final-certificate/submission.md`.
