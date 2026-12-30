# 1.2.12 · PR 03 — Expandable live logs and diagnostics

**Awaiting manual acceptance** · After [PR 01](01-status-and-lifecycle.plan.md) and [PR 02](02-live-run-overview.plan.md) · [Architecture](../../architecture.md#live-run-monitoring) · [Roadmap](../README.md#checkpoint-1212--live-run-monitoring-and-execution-transparency)

## Problem and outcome

Before: Raw JSON shows structured events, not provider console output. Investigating a startup warning means leaving Run Detail. After: expand a searchable, sanitized log tail without cluttering the overview. Keep “Open HF job” for full provider diagnostics. No arbitrary raw stream, durable log archive, new credentials, automatic retry or job control in this panel.

```mermaid
flowchart LR
  S[Existing provider snapshot] --> E[Structured progress and backfill unchanged]
  S --> F[Optional safe line projection]
  F --> B[Bounded in-memory tail per attempt]
  B --> A[Authenticated run-scoped read]
  A --> V[Expanded viewer]
  V --> X[Filtered copy or download]
```

## Wireframes (synthetic safe summaries)

```text
Training · Step 6/10                                  ● Live
▸ Execution details
▸ Live logs · sanitized                               [Open HF job ↗]
▸ Recipe
```

```text
▾ Live logs · sanitized                 ● Live · last refreshed 3s ago
[All] [Info] [Warnings] [Errors]        [Search messages…            ]
Time (UTC)   Level     Message
07:00:30     INFO      Worker environment ready
07:01:05     INFO      Model weights loaded
07:01:10     WARNING   Resource sample unavailable
07:02:12     INFO      Validation completed · step 6
Showing 4 matching entries · older lines omitted
[✓] Auto-scroll   [Copy logs] [Download .txt]          [Open HF job ↗]
```

```text
▾ Live logs · paused while reading               [Jump to latest · 12]
[Errors]  [upload ×]
07:03:28     ERROR     Checkpoint upload failed
[Copy logs] [Download .txt]                      [Open HF job ↗]

Loading… | No safe messages yet | No matches [Clear filters]
Log refresh interrupted · showing last snapshot [Retry] [Open HF job ↗]
Job finished · final snapshot · earlier logs unavailable [Open HF job ↗]
```

## Contract and limits

- Distinguish overview (now), timeline (structured history) and logs (recent diagnostics). The existing sync already reads provider output for GG_EVENT and evaluation progress. Never disable that path when collapsed. No second continuous provider reader.
- Only while expanded, request diagnostics through the existing authenticated backend, keyed by output root, run and attempt. Resolve the provider reference from the recorded run, never a browser-supplied account, URL or job ID. Reuse the next sync snapshot; allow a bounded one-shot read on opening an already finished run if supported. Otherwise show unavailable. No dedicated background collector.
- Proposed response: snapshot identity, truncation flag, refresh time, and ordered entries with stable source position when available, optional UTC timestamp, severity and safe text. Replace the entire tail on refresh rather than appending repeated snapshots. Preserve legitimate identical consecutive messages. Never invent timestamps or infer severity from arbitrary substrings.
- Start with at most 500 entries, 1 KiB per line and 256 KiB total UTF-8 text, dropping oldest entries first. Bound diagnostic parsing independently of event ingestion. Skip oversized or unknown input before formatting; render known safe templates with validated numeric fields. Drop unrecognized text, credentials, environment, command lines, URLs with secrets, stack payloads, private paths, prompts, completions and traces. No raw fallback in errors, persistence or exports.

## Proposed folder structure

```text
src/gradient_gym/
  execution/providers/huggingface/jobs.py  existing snapshot source
  pipeline/remote.py                       reuse structured sync pass
  pipeline/job_diagnostics.py              safe projection and bounded snapshot
  api/jobs.py                              authenticated run-scoped access
dashboard/src/features/compute/monitoring/
  useJobLogs.ts                            validated request, cleanup and stale protection
  JobLogs.tsx                              disclosure, filters and scroll behavior
  logView.ts                               pure filtering and plain-text export
  JobLogs.test.tsx
tests/integration/test_jobs.py
tests/unit/test_job_diagnostics.py
```

## Implementation checklist

- [ ] Define safe templates and test hostile input before exposing a route. Validate run ownership and attempt identity. Keep diagnostic errors independent from sync, cost and run outcomes.
- [ ] Implement bounded on-demand reads. Abort and discard late responses on close, run switch or unmount. Stop refresh at terminal state. Clear transient data on expiry; no browser persistence or duplicate provider polls.
- [ ] Add keyboard disclosure and labelled filters. Pause auto-scroll when reading older lines; resume explicitly. Preserve filters across refresh, clear on run change. Use plain text, readable wrapping, severity labels and theme tokens. Never announce every line.
- [ ] Copy/download only the visible filtered sanitized snapshot in plain text on explicit action. Disable when empty; report clipboard failure. Provide provider link in degraded states.
- [ ] Test fake snapshots, overlapping reads, legitimate duplicates, truncation, missing time, reconnect, empty filters, closed panel, authorization failures, malformed input, ANSI/HTML, secrets split across lines, exports and continued GG_EVENT ingestion.
- [ ] Manual: replay synthetic warnings and upload failure, pause scroll, filter, copy and download. Verify only safe matching text survives. Collapse, switch runs, reopen and check isolation. Simulate unavailable logs while overview and charts continue. Check mobile, keyboard and both themes.

## Verification and acceptance

- [x] Run `make check` and `make web` with offline fixtures. Record results and limitations here. No paid runs, retries or Hub writes.
- [ ] Complete the manual walkthrough above and request user acceptance separately. After acceptance, link this plan to the monitoring section of the Hugging Face Jobs how-to in [the handbook](../../handbook/README.md).

Offline evidence: `make check` (308 Python tests) and `make web` (59 dashboard tests and production build) passed. No live provider or interactive browser verification. Human acceptance: pending. Open questions: none blocking implementation.
