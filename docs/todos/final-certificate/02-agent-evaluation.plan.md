# FC-02 · Official agent evaluation

**Draft** · [Roadmap and shared checks](README.md) · [Architecture](../../architecture.md#final-certificate-proposed)

An MBPP pass flag cannot describe an agent that ran Python twice but never submitted. Record that episode as a zero with its termination reason.

```mermaid
flowchart LR
    A["Task and model revision"] --> B["Sandbox episode"]
    B --> C["Official grader"]
    C --> D["Attempt records"]
    D --> E["Task means and diagnostics"]
```

## Contract and limits

Follow [Unit 5 evaluation](https://github.com/huggingface/training-agents-course/blob/main/scripts/unit5/evaluate_data.py). Use a training-split development adapter, never the default public split during iteration. Preserve the official invocation for FC-07. Decide whether the pinned runner exposes enough structured output via --dump-runs before writing an adapter. No new grader or local execution of generated Python.

## Implementation and acceptance

- [ ] Pin environment, server, sandbox, grader, base tokenizer/template, sampling (temperature 1.0), ten turns and tool schemas. Reset between episodes; preserve state across run_python calls within one episode. Stop at submit_answer.
- [ ] Run only in an isolated, network-disabled sandbox without credentials or host mounts. Keep gold data outside the model context. Fail closed when isolation is unavailable.
- [ ] Persist task ID, difficulty, model revision, attempt index, reward, grading status, turns, token usage where available, tool errors and ending. Keep raw private output restricted. Distinguish missing telemetry from a graded zero.
- [ ] Add development baseline replay and per-difficulty, timeout and submission diagnostics in CLI and dashboard. Invalidate baseline reuse on protocol changes; retain historical replay.
- [ ] Offline tests: simulate state reuse, fresh resets, tool errors, turn exhaustion, duplicates, malformed logs and missing grades. Compare parsed results with a pinned upstream fixture.
- [ ] Manual review: replay one correct submission and one timeout. Expect mean 0.5, distinct endings and identical summaries. Separately approve and record a real development baseline.

**Evidence:** Not run. Record commands, results, limitations and explicit acceptance separately. After acceptance: `docs/handbook/final-certificate/agent-evaluation.md`.
