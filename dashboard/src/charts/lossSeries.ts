import type { Run } from "../api/client";

type Point = [step: number, value: number];

// Use journal order, not a step-keyed map: both fields can occur on one event.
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
