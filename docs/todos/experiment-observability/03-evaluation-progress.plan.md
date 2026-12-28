# Checkpoint 1.2.1 · Observability PR 03 — Live evaluation progress

**Awaiting acceptance** · Implementation approved · After [PR 01](01-run-timeline.plan.md) and [PR 02](02-hardware-telemetry.plan.md) · Proposed branch: `feature/evaluation-progress` → main.
[Roadmap](../README.md#checkpoint-121--experiment-observability) · [Architecture](../../architecture.md#experiment-observability-planned)

## Which model is being evaluated?

Before: the local timeline can show only “Deployment queued” while the course worker reports:

```text
[eval] /models/base: server up, evaluating 771 problems
[eval] /models/base: 25/771, running mean 0.5333
```

After: **Base model · 25/771 generations · 3.2% complete · running mean 53.33% (partial)**. Full SFT is waiting. The denominator is 257 tasks × 3 samples per model, not 771 independent tasks. One existing paid evaluation runs both models sequentially, 1,542 generations total. A Quick training profile does not shrink this benchmark.

## Progress and final results

Illustrative later snapshot, not measured performance:

```text
Evaluation Progress ⓘ                                        ● Running
Base model · Qwen3-1.7B
████████████░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░  25%
193 / 771 generations                      Running mean 48.2% · partial

Fine-tuned model · Full SFT
░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░   0%
Waiting for base model evaluation

Preliminary results · Final comparison available after verification
```

Show a waiting label instead of a score for an unstarted arm. A running mean is a fraction of tests passed, not a task success rate. If progress is missing, show “Waiting for progress” or “Last update …”, not a fabricated zero. Do not infer failure from silence. Distinguish finalizing, failed and canceled jobs from completed comparisons.

```text
Results · verified                                      [Export course report]
Base                    Full SFT                  Gain
42.00%                  47.00%                    +5.00 pp
Better 84               Worse 56                  Tied 117       257 tasks
```

Synthetic final example. Display only supported receipt fields. No task-level confidence intervals, p-values or reconstructed predictions from aggregate logs. Keep the local paired development workflow independent.

## Integration diagram

```mermaid
flowchart LR
  T[257 MBPP tasks] --> B[Base · 771 generations]
  T --> S[Full SFT · 771 generations]
  B --> U[Course unit tests]
  S --> U
  U --> L[Worker stdout]
  L --> P[Allowlisted progress parser] --> O[Provisional observations]
  O --> D[Dashboard and CLI]
  U --> R[Course receipt] --> V[Validate and persist comparison] --> D
```

The diagram shows shared tasks, not parallel jobs. [launch.py](../../../src/gradient_gym/execution/launch.py) forwards course output; [remote sync](../../../src/gradient_gym/pipeline/remote.py) currently imports only `GG_EVENT` records. Extend the consumer of the existing log fetch, not the pinned evaluator or model command.

- Isolate course-specific recognition in a pure adapter outside the provider SDK and the fingerprinted local evaluator. Gate by evaluation stage and supported protocol. Parse only anchored, known server-start and progress lines for `/models/base` and `/models/sft`. Ignore unrelated output; never send arbitrary logs to the browser.
- Produce typed provisional observations with run, attempt, arm, kind, done, total, optional mean and observation time. Validate integer bounds, expected total and finite means in [0,1]. Use observed time, not invented generation timestamps.
- Deduplicate repeated log snapshots by attempt, arm, kind and count. Preserve partial means of zero. Reject conflicting duplicates, avoid regressing on late data, and separate retries. Use the local journal cursor without consuming worker sequence numbers. Do not require these derived observations in the worker receipt. Replayed progress must not duplicate timeline rows.
- Keep [course result validation](../../../src/gradient_gym/evaluation/course.py) authoritative. Never use a progress line, 100% bar or provider completion alone as success. Preserve final scores, better/worse/tied totals, checkpoint lineage and report export. A valid receipt must still work without interim logs.
- Render labeled native progress bars and a compact timeline group. Announce arm changes, not every poll. Validate responses with Zod; retain the last valid snapshot on reconnect and clear it on run changes. Use shared InfoHint, tabular numerals and text status in both themes.

## Integrated Run Detail wireframe

```text
Workspace / Run detail                              [Verify]
Run overview · status · model · method · dataset · duration · estimate
Remote job · provider · hardware · last sync    [Open HF job ↗] [Cancel]
  Training source only: [Verified checkpoint ↗] [Review evaluation]
Hardware Resources ⓘ                         live | recorded | unavailable
  CPU · RAM · GPU · VRAM · history chart
Training                                    OR   Evaluation
  Loss · learning rate · gradient norm           Base and Full SFT progress
Results · verified scores · gain · supported statistics · report
Run Timeline ⓘ                    [Timeline] [Metrics] [Raw JSON]
▸ Technical details · recipe · environment · artifacts · private storage
```

Keep primary actions near the relevant run, cancellation separate and only while eligible. Hide inapplicable sections. Training retains sparse validation markers and shows learning rate and gradient norm only when recorded. Stack panels on narrow screens. Do not duplicate the timeline, move paid approval into a chart, or require a browser for monitoring.

## Implementation and acceptance checklist

Offline verification: `make check` and `make web` passed. Show provisional per-model progress and gate final results on the sealed comparison. Read-only transcript replay recovered 32 observations per arm. Browser walkthrough and human acceptance remain open; no new paid validation.

- [x] Add sanitized transcript fixtures and adapter tests for both arms, repeated logs, malformed counts, unrelated lines, changed formats and zero means.
- [ ] Integrate into the existing monitor and PR 01 journal. Test reconnect, out-of-order lines, partial-only failure, missing progress with valid receipt and invalid receipt despite complete bars.
- [x] Expose the same provisional values through the CLI and dashboard. Preserve the pinned script, command, protocol, provenance and existing real-score validation.
- [ ] Implement progress, result handoff and Run Detail layout. Cover stale state, accessible names, keyboard use, narrow screens, theme changes and switching between evaluation and source.
- [x] Run `make check` and `make web` with fake Jobs. Assert no extra provider submission, no raw log leakage and no change to local paired reports.
- [ ] Manually replay 25/771 → 193/771 → base finished → SFT running → finalizing → verified. Expect no gain before verification. Confirm 257 outcomes and matching exported report. Replay cancellation and confirm no false success.
- [ ] Record evidence and limitations separately from acceptance. After explicit acceptance add the evaluation walkthrough to `docs/handbook/experiment-observability.md` and link the guide from the handbook and roadmap.

Open question: how often does each supported course revision flush progress? Show last observed counts, never extrapolate. No retraining, evaluator edits, automatic retries, paid jobs or certificate submission.
