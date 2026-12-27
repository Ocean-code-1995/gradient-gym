---
name: typescript
description: "Define or review strict TypeScript types, dashboard API contracts, SSE parsing and event reconciliation."
---

# TypeScript

Inspect the actual dashboard tsconfig and published backend schema. Prefer strict checking, noUncheckedIndexedAccess and exactOptionalPropertyTypes. Parse external JSON as unknown and validate at runtime. Avoid unchecked casts, any and non-null assertions. Regenerate generated types from their source when tooling exists; never hand-patch generated output.

Keep validation at the transport boundary and [React state](../react-ui/SKILL.md) in the view or hook. Distinguish editable input from normalized responses: a YAML draft may omit fields Python supplies. Send the input for backend validation, then validate the returned recipe with Zod. Do not copy backend defaults, split policy or approval rules into components.

Preserve wire field names. Convert to app naming at one boundary. Use discriminated unions for event kinds and exhaustive handling. Distinguish absent, nullable and zero values. Surface unsupported schema versions before updating state.

Use the history cursor for live handoff. Deduplicate by run and event identity, never by step: validation and training can share a step. Preserve stage identity when steps restart. Test duplicates, gaps, out-of-order delivery, malformed data and reconnects against representative backend fixtures. Check actual type-check and test scripts before running them.

## Exported dashboard contracts

Use TSDoc on exported clients, hooks, transformations and components with non-obvious behavior. Start with the consumer-visible result. Explain cache identity, subscription cleanup, retry or failure semantics only when relevant. Use `@param`, `@returns` and `@throws` for meaning, not to restate types. For example, [reconcile](../../../dashboard/src/features/runs/events.ts) returns the same run for replay but returns `undefined` to request a history refresh.

Make public inputs and ambiguous outputs explicit. Preserve contextual inference for local callbacks and straightforward JSX; infer validated data from the schema instead of maintaining a second interface. Avoid boilerplate for trivial presentation components.
