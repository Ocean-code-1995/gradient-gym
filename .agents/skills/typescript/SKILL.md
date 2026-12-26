---
name: typescript
description: "Define or review strict TypeScript types, dashboard API contracts, SSE parsing and event reconciliation."
---

# TypeScript

Inspect the actual dashboard tsconfig and published backend schema. Prefer strict checking, noUncheckedIndexedAccess and exactOptionalPropertyTypes. Parse external JSON as unknown and validate at runtime. Avoid unchecked casts, any and non-null assertions. Regenerate generated types from their source when tooling exists; never hand-patch generated output.

Preserve wire field names. Convert to app naming at one boundary. Use discriminated unions for event kinds and exhaustive handling. Distinguish absent, nullable and zero values. Surface unsupported schema versions before updating state.

Use the history cursor for live handoff. Deduplicate by run and event identity, never by step: validation and training can share a step. Preserve stage identity when steps restart. Test duplicates, gaps, out-of-order delivery, malformed data and reconnects against representative backend fixtures. Check actual type-check and test scripts before running them.
