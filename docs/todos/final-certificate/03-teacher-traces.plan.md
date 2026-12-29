# FC-03 · Environment-aligned teacher traces

**Draft** · [Roadmap and shared checks](README.md) · [Architecture](../../architecture.md#final-certificate-proposed)

A question and gold answer are not a demonstration. Turn a solved training task into a sequence of assistant calls and tool results, ending with a graded submission.

```mermaid
flowchart LR
    A["Training task"] --> B["Teacher in FC-02 sandbox"]
    B --> C{"Valid and reliably graded?"}
    C -->|No| E["Exclusion counts only"]
    C -->|Yes| F{"Correct?"}
    F -->|Yes| D["Private successes for SFT"]
    F -->|No| G["Private failures if retention permitted"]
```

## Contract and limits

The [course OpenCode traces](https://huggingface.co/datasets/training-agents-course/smoldataenvs-opencode-traces) use a different tool interface. The [project](https://github.com/huggingface/training-agents-course/blob/main/units/en/unit7/the-project.mdx) reports a 0.006 score after that transfer. Do not rename calls or train on those traces by default. Choose a teacher whose terms permit distillation and whose data handling is approved. A cheaper base-model rejection-sampling pilot is optional, not a second required pipeline.

Separate retention from eligibility. A valid wrong submission can be useful for diagnosis without becoming an SFT target. Retain it privately only when permitted by data rights, privacy rules and storage budget; otherwise keep counts only. Record the producer revision and retention deadline. [FC-06.1](06.1-preference-dpo.plan.md) reuses this capture format but generates fresh paired attempts from the SFT parent. Teacher failures are not automatically preference data.

## Implementation and acceptance

- [ ] Select 20–30 training tasks across difficulties. Predeclare teacher revision, generation settings, attempts per task, budget and minimum useful coverage. No eval, test or development rows in the training corpus.
- [ ] Reuse FC-02 tools and grader. Route only correct, reproducible sequences into SFT. Separate valid unsuccessful attempts from infrastructure failures, answer leakage, malformed roles, unmatched calls, unsafe actions and duplicates. Record exclusion reasons without retaining invalid payloads.
- [ ] Preserve messages, tool definitions, call IDs, observations, task/source IDs, settings and grader provenance. Keep private files out of Git and public exports.
- [ ] Measure success, tokens, cost per accepted trace and coverage by difficulty. Estimate scale-up cost and request approval before expanding. Reserve independent development demonstrations for validation loss only, never optimizer input.
- [ ] Offline tests: reject OpenCode-only tools, injected gold answers, duplicate successes, held-out IDs and incorrect submissions.
- [ ] Test retention on and off. A valid wrong submission must never enter SFT; a sandbox crash must never enter the unsuccessful trajectory pool.
- [ ] Manual review: inspect a synthetic success, wrong answer and crash. With retention permitted, expect one demonstration, one private failure and one excluded attempt. Use pilot evidence to decide whether to scale.

**Evidence:** Not run. Record commands, results, limitations and explicit acceptance separately. After acceptance: `docs/handbook/final-certificate/teacher-traces.md`.
