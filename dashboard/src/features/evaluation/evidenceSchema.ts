import { z } from "zod";
const n = z.number(),
  pair = z.tuple([n, n]),
  enabled = z.boolean();
export const settings = z.strictObject({
  seed: n.int().min(0).max(4294967295),
  significance_level: n.gt(0).lt(1),
  minimum_effect_pp: n.min(0).max(100),
  bootstrap: z.strictObject({ enabled, n_resamples: n, confidence_level: n }),
  sign_test: z.strictObject({ enabled, alternative: z.literal("two-sided") }),
  permutation_test: z.strictObject({ enabled, n_permutations: n }),
  subsampling: z.strictObject({
    enabled,
    n_resamples: n,
    fractions: z.array(n),
    replacement: z.literal(false),
  }),
});
/** Validate server evidence before rendering or exporting any estimates. */
export const analysis = z.object({
  version: z.literal(1),
  evaluation_id: z.string(),
  settings,
  markdown: z.string(),
  path: z.string().optional(),
  source: z.enum(["aggregate", "task-level"]),
  profile: z.string(),
  interval_source: z.string(),
  base: n,
  sft: n,
  gain_pp: n,
  relative_pct: n.nullable(),
  interval_pp: pair.nullable(),
  confidence: n.nullable(),
  better: n,
  worse: n,
  tied: n,
  attempts: n,
  tasks: z.array(z.object({ task_id: n, base: n, sft: n, gain: n })),
  behavior: z.record(z.string(), z.record(z.string(), n)),
  sign_p: n.nullable(),
  permutation_p: n.nullable(),
  win_rate: n.nullable(),
  ratio: n.nullable(),
  interpretation: z.string(),
  verdict: z.string(),
  practical: z.boolean().nullable(),
  alpha: n,
  threshold: n,
  histogram: z.array(z.object({ low: n, high: n, count: n })),
  arms: z
    .array(
      z.object({
        interval: pair,
        bins: z.array(z.object({ low: n, high: n, count: n })),
      }),
    )
    .optional(),
  subsets: z.array(
    z.object({ size: n, median_pp: n, range_pp: pair, positive: n }),
  ),
});
export type Report = z.infer<typeof analysis>;
export const pct = (v: number) => (100 * v).toFixed(2) + "%";
export const pp = (v: number) => (v > 0 ? "+" : "") + v.toFixed(2) + " pp";
