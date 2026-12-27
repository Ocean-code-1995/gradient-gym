import type { Run } from "../api/client";

type Point = [step: number, value: number];

/**
 * Project training events in journal order without deduplication.
 *
 * @returns Separate series preserving zeros and shared steps. Missing metrics
 * and events without a training step do not supply points.
 */
export function lossSeries(events: Run["events"]) {
  const train: Point[] = [],
    validation: Point[] = [];
  for (const row of events) {
    if (row.stage !== "training" || row.step === undefined) continue;
    if (row.loss !== undefined) train.push([row.step, row.loss]);
    if (row.eval_loss !== undefined) validation.push([row.step, row.eval_loss]);
  }
  return { train, validation };
}
