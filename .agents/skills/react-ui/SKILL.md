---
name: react-ui
description: "Design, implement or review React dashboard views, live charts, subscriptions, accessibility and browser interactions."
---

# React UI

Follow the [UI sub-plan](../../../docs/todos/dashboard-ui.plan.md) and [architecture](../../../docs/architecture.md). The optional [dashboard](../../../dashboard/package.json) is implemented; check current source before treating planned features as available. Keep training functional without Node, a browser or the API.

Apply the [design system](../../../docs/todos/dashboard-ui.plan.md#design-system) rather than copying gateway styles or default component themes. Use shared semantic tokens, Geist and tabular Geist Mono metrics. Prefer aligned rows, compact tables, context-preserving drawers and chart-led layouts. Keep primary actions distinct from destructive ones.

Use the shared InfoHint with Lucide Info (ⓘ) and a typed help topic. Keep hover/focus explanations short; put examples and links in the click/tap popover. Check keyboard dismissal, restored focus, both themes, System preference, reduced motion and narrow layouts. For charts preserve raw measurements, label optional smoothing and keep comparison colors stable across related views.

Apply the [ownership rubric](../repo-architecture/SKILL.md#dependency-review) around 150 lines per component, not per file. In [Compute.tsx](../../../dashboard/src/features/Compute.tsx), review Machine, Compute and RemoteRun separately. Quote expiry and approval have their own timer and request identity. Extract them together into a hook such as `useJobReview` when refactoring: test edits, expiry and stale replies without rendering the hardware selector. Keep simple view controls local. The backend decides eligibility and cost; the UI shows those decisions and requests explicit confirmation.

Keep transport and event reconciliation outside presentational components. Use TanStack Query for server history when available, local state for view controls and pure selectors for chart series. Isolate SSE connections and ECharts lifecycles in adapters or hooks. Close subscriptions and dispose charts on run changes or unmount; ignore late responses from the previous run.

Plot training and validation against stage-local step. Show validation only at measured points; missing telemetry is not zero. Distinguish stale connections from stopped jobs. Label units, provide accessible summaries and do not rely solely on color. Render untrusted trace text as text, never executable HTML.

Test replay, reconnect, sparse metrics, run switching and stale events with offline fixtures. Check browser resizing, keyboard access and empty/error states. Use [TypeScript contracts](../typescript/SKILL.md) at the transport boundary.
