import { event, type Run } from "../../api/client";

/**
 * Check run identity and contiguous event IDs starting at one.
 * If the stream overtook this response, retain the longer journal and its stage.
 *
 * @throws Error if the response belongs to another run or has invalid ordering.
 */
export function historySnapshot(id: string, snapshot: Run, current?: Run): Run {
  if (
    snapshot.id !== id ||
    snapshot.events.some(
      (row, index) => row.run_id !== id || row.id !== index + 1,
    )
  )
    throw Error("Invalid run history. Refresh to reconnect.");
  if (current && current.events.length > snapshot.events.length)
    return { ...snapshot, stage: current.stage, events: current.events };
  return snapshot;
}

/**
 * Append only the next journal ID, even when two events share a training step.
 *
 * @returns The original run for replay, or undefined to request fresh history
 * on malformed data, a different run or a gap.
 */
export function reconcile(run: Run, data: string): Run | undefined {
  let raw: unknown;
  try {
    raw = JSON.parse(data);
  } catch {
    return;
  }
  const parsed = event.safeParse(raw);
  if (!parsed.success || parsed.data.run_id !== run.id) return;
  const row = parsed.data;
  const cursor = run.events.at(-1)?.id ?? 0;
  if (row.id <= cursor) return run;
  if (row.id !== cursor + 1) return;
  return { ...run, stage: row.stage, events: [...run.events, row] };
}
