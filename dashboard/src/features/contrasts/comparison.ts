import { z } from "zod";
import { analysis } from "../evaluation/evidenceSchema";
import { attempt } from "../evaluation/FailureBreakdown";
import { readings } from "../runs/resources";
const n = z.number(),
  s = z.string();
const arm = z.object({
  run_id: s.optional(),
  config: z.record(s, z.unknown()),
  metrics: z.record(s, n.nullish()),
  series: z.array(
    z.object({
      step: n,
      grad_norm: n.optional(),
      learning_rate: n.optional(),
      clip_limit: n.optional(),
      above_limit: n.optional(),
      loss: n.optional(),
      eval_loss: n.optional(),
    }),
  ),
  resources: readings.nullish(),
  start: n.nullish(),
  duration: n.nullish(),
  window: z.record(s, n).optional(),
});
const outcome = attempt
  .pick({ passed: true, phase: true, outcome: true })
  .extend({ outcome: attempt.shape.outcome.nullable(), phase: s.nullable() });
export const comparison = z.object({
  spectrum: z
    .object({
      role: n,
      captures: n,
      groups: z.record(
        s,
        z.object({
          eligible: n,
          rho: n.nullable(),
          points: z.array(
            z.object({ name: s, snr: n, rms: n, selected: z.boolean() }),
          ),
        }),
      ),
    })
    .optional(),
  version: z.literal(1),
  arms: z.tuple([arm, arm]),
  lineage: z.enum(["matched", "exploratory"]),
  checks: z.record(s, z.boolean().nullable()),
  matches: z.array(
    z.object({
      id: s,
      date: s,
      profile: s,
      reverse: z.boolean(),
      aggregate: z.boolean(),
      replay: z.boolean(),
      scorer: s,
      settings: z.record(s, z.unknown()),
      protocol: s,
      fingerprint: s,
    }),
  ),
  damaged: z.array(s),
  report: analysis.optional(),
  pairs: z
    .array(
      z.object({
        task: n,
        attempt: n,
        total: n,
        seed: n.nullable(),
        r: outcome,
        c: outcome,
      }),
    )
    .optional(),
  matrix: z.tuple([n, n, n, n]).optional(),
  mcnemar: n.nullish(),
  retained: z.boolean().optional(),
});
export type Data = z.infer<typeof comparison>;
export type Pair = NonNullable<Data["pairs"]>[number];
export const views = [
  "Overview",
  "Training",
  "Performance",
  "Statistics",
  "Diagnostics",
  "Resources",
  "Configuration",
];
export const colors = ["#4295e8", "#ec893d"] as const;
export type Options = Record<string, string>;
export type ViewProps = {
  data: Data;
  labels: string[];
  options: Options;
  set: (key: string, value: string) => void;
};
export function compatible(data: Data) {
  return !!(data.checks.objective && data.checks.dataset && data.checks.split);
}
export function display(value: number | null | undefined, digits = 2) {
  return value == null
    ? "—"
    : value.toLocaleString("en-US", {
        maximumFractionDigits: digits,
        minimumFractionDigits: digits,
      });
}
