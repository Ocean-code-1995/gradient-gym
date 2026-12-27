# Plan 07 (PRs 07a and 07b) — Dashboard architecture

**07a merged · 07b awaiting acceptance** · [Checkpoint 1.2.1](README.md) · Two sequential PRs; land a before branching b.

**Depends on:** 04–06 provide profiles, operations and normalized provider contracts. Follow the [UI plan](../dashboard-ui.plan.md#proposed-module-ownership).

## Problem and example

Before 07a and 07b, App owned navigation, forms, validation, history and submission. Compute combined hardware selection, quote expiry, mutations, monitoring and results. The transport module mixed wire schemas and live reconciliation.

```
Before: App → inline fetch, form state, review, history, recovery
After:  AppShell → WorkspaceRouter → ExperimentSetup
        ExperimentSetup → useExperimentDraft + useExperimentSubmission
```

## Proposed boundaries

Under `dashboard/src/`, keep `main.tsx` for bootstrapping, `app/` for routing and providers, `api/` for the client and Zod contracts. Co-locate hooks and components under `features/{experiments,compute,runs,evaluation,explorer}/`. Keep ECharts lifecycle in `charts/` and accessible controls in `ui/`. Extract one tested boundary at a time; do not scaffold unused folders.

## Phase 2 review · `a407c78`

Tested the actual transport.ts recipe schema used on YAML blur against configs/experiments/*.yaml. Python load_recipe accepted all three. Zod rejected both local recipes for omitted run_name, tags and artifacts, and mbpp-hf.yaml for run_name, tags and save.checkpoints. Those defaults belong to Python. Compute also supplies its own machine and duration defaults.

**Decision:** Parse YAML syntax locally, send the raw mapping to POST /api/check and strictly validate its normalized response. Preserve the output_dir restriction. Keep invalid text and the last valid draft separately within one root; block submission while invalid or pending. Ignore stale validation and preview responses. Preserve imported execution choices. Discard approvals on edits, navigation, expiry or root change. Root changes currently reload the page; warn before discarding edits.

## Phase 3 handoff (combined target)

Consume 05 action eligibility instead of inferring it from candidate/prepared flags. Invalid edits revoke approval immediately, even before blur. Key review responses by root, stage, source, request key and draft generation; discard stale responses and send only the exact request plus opaque approval from 06. On lost response, recover by key instead of issuing another submission. Course evaluation always has a separate review. Test reordered responses and reload with a pending job.

Keep raw stream events distinct from 03 metric rows. Feed a combined loss/eval_loss event through live, reconnect and sealed chart paths; both series must agree including zero and gaps. Do not put split arithmetic or receipt validation in React.

**Out of scope:** Visual redesign, new provider functionality, a global state framework or new paid actions.

## Phase 4 scope

Separate editable setup and paid confirmation from long-lived subscriptions and result views. The existing dashboard has only four component tests.

## Delivery checklists

### 07a — Recipe setup and approval

Branch: `fix/dashboard-review`

- [x] Normalize the three YAML recipes through Python. Extract draft, preview and quote ownership, consume 05a eligibility and guard edits, expiry and lost responses. Keep the existing monitor and results rendering.
- [x] Test invalid edits, stale blur/preview responses, changed offers, root switches and separate evaluation approval. Manually import all presets, edit after review and confirm no stale start can fire.
- [x] Record offline checks, manual results and limitations separately for this PR. Verify the current client and worker still function without the second PR.

### 07b — Monitoring and results

Branch: `refactor/dashboard-architecture`

- [x] Extract navigation, subscriptions, recovery, charts and results around the 07a draft boundary. Keep wire contracts stable. Limit explorer changes to shared state ownership.
- [x] Test combined loss events, zero, malformed events, reconnects, failed cancellation and run switching. Walk Smoke and fake Jobs at desktop and mobile widths with keyboard and reduced motion; compare live and sealed charts.
- [x] Record offline checks, manual results and limitations separately for this PR. Re-run the first PR’s fixtures before closing the plan.

## Combined acceptance reference

The checks below detail the two scopes above, not a third PR.

- Capture the existing smoke, local Quick and simulated remote workflows. Preserve hash links, output-root selection, draft behavior, help and themes.
- Extract navigation, history, recipe editing and preview/submission. Prevent late requests from replacing newer selections. Render backend defaults and constraints instead of copying policy.
- Split compute into hardware selection, quote review, monitoring and checkpoint actions. Clear approvals on input changes. Only explicit confirmation may start paid work.
- Separate run details, statistics and explorer filters. Keep a single stream owner per active run, stable query keys, sparse events and chart cleanup.
- Import the three actual YAMLs and compare with Python defaults, including HF execution settings. Test out-of-order blur responses, invalid edits, root changes and stale SSE or polling callbacks after switching runs.
- **Automated:** Run `make web`. Extend [React fixtures](../../../dashboard/src/features/Compute.test.tsx) for invalid YAML, stale previews, run/root switches, reconnection, malformed events, zero metrics, price changes, expiry, failed cancel and separate evaluation approval.
- **Manual:** Walk through Smoke and fake Jobs at desktop and 375 px widths with keyboard navigation, light/dark themes and reduced motion. Confirm focus, info hints, distinct losses, intact reports and no duplicate submissions after reload.

**07a evidence:** Approved from `ff10d32`. [Setup](../../../dashboard/src/features/experiments/ExperimentSetup.tsx) keeps raw edits apart from the last valid draft. The API supplies the remote preset and normalizes sparse YAML. Saved actions already use backend eligibility. [Paid review](../../../dashboard/src/features/compute/useJobReview.ts) checks key, stage, source and profile. A pending key is saved per root in session storage before sending; a lost response can be checked in the same tab after reload without resubmission. Check run history and provider Jobs before manually clearing an unresolved attempt. Closing the tab can lose that marker.

Offline `make check` passed (176 tests, lint, formatting, types and lock). `make web` passed (13 tests, TypeScript and production build). To repeat the walkthrough, use fake Jobs and import each file in `configs/experiments/` under Advanced settings & YAML, then leave the editor. Check the 1.7B, 0.6B and remote presets. Review a probe, edit YAML and verify that confirmation disappears before blur. The production bundle in jsdom against loopback FastAPI loaded all three, retained checkpoint defaults and sent zero starts. Browser helper unavailable; real browser layout and interaction checks remain for 07b. No live Hub or paid hardware. Human acceptance pending.

**07b evidence:** Approved from `723fef8`. [App shell](../../../dashboard/src/app/AppShell.tsx) coordinates navigation and drafts. [Run detail](../../../dashboard/src/features/runs/RunDetail.tsx) owns recovery and results. The [client](../../../dashboard/src/api/client.ts) validates wire data; [useRun](../../../dashboard/src/features/runs/useRun.ts) restores history and reconnects after the latest committed cursor. [Loss projection](../../../dashboard/src/charts/lossSeries.ts) preserves zero and both fields in one training event without creating missing measurements.

Offline `make check` passed (176 tests, lint, format, types and lock). `make web` passed (17 tests including 07a fixtures, TypeScript, production build). Tests cover malformed and duplicate events, gaps, reconnect, late history and polling, failed cancellation, run switching and live versus sealed loss points.

Headless Chromium walkthrough against temporary loopback storage and fake Jobs at 1280 and 375 px, reduced motion, dark/light and system selection: open profile help by keyboard, Escape with focus retained, review and confirm Smoke, watch the SVG persist through updates, open the report and reload. Both widths retained step 10, train 0.4615 and validation 0.5714 with no page overflow. Confirm a simulated probe and reload: monitoring resumed with one start per walkthrough. No real training, Hub or GPU calls. Human acceptance pending.

**After acceptance:** Update existing workflow guides only if navigation instructions changed; keep component ownership in `docs/architecture.md`.
