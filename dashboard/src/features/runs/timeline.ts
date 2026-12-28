import type { Run } from "../../api/client";
type Entry = Run["events"][number];
export const columns = [
  "step",
  "loss",
  "eval_loss",
  "learning_rate",
  "grad_norm",
  "epoch",
] as const;
export type Metric = (typeof columns)[number];
export type Group = {
  key: string;
  entries: Entry[];
  values: Partial<Record<Metric, number>>;
};

export function describe(e: Entry): string {
  if (e.stage === "course_progress")
    return [
      e.arm,
      e.done + "/" + e.total,
      e.running_mean != null
        ? (100 * e.running_mean).toFixed(2) + "% partial"
        : "Server ready",
    ].join(" · ");
  const message =
    e.kind ??
    e.detail ??
    (e.device
      ? [e.device, e.precision].join(" ")
      : e.train_samples_per_second != null
        ? e.train_samples_per_second + " samples/s"
        : [e.stage, e.status].join(" "));
  return String(message).replaceAll("_", " ");
}

export function category(e: Entry): string {
  if (e.category) return e.category;
  if (e.eval_loss != null) return "validation";
  if (e.stage === "complete") return "artifacts";
  if (e.stage === "training" && !e.device && !e.detail) return "training";
  return "setup";
}

/** Merge sparse step values for presentation only. Keep every original cursor. */
export function groupSteps(rows: Entry[]): Group[] {
  const groups = new Map<string, Group>();
  for (const e of rows) {
    if (
      e.step == null ||
      (e.loss == null &&
        e.eval_loss == null &&
        e.grad_norm == null &&
        e.learning_rate == null)
    )
      continue;
    const key = JSON.stringify([e.run_id, e.attempt, e.stage, e.step]);
    const group: Group = groups.get(key) ?? { key, entries: [], values: {} };
    for (const k of columns)
      if (typeof e[k] === "number") group.values[k] = e[k];
    group.entries.push(e);
    groups.set(key, group);
  }
  return [...groups.values()];
}
