import { z } from "zod";

export const labels = {
  reward: "Reward ↑ (0–1)",
  seconds: "Train seconds ↓",
  peak: "Peak GiB ↓",
  throughput: "Samples/s ↑",
  parameters: "Trainable parameters",
  adapter_mb: "Adapter files (MB)",
  merged_mb: "Merged weights (MB)",
  export_seconds: "Adapter export + verification (s)",
  estimate: "HF estimated USD ↓",
};
export type Axis = keyof typeof labels;
export const axes = Object.keys(labels) as Axis[];
export const report = z.object({
  reference: z.string(),
  method: z.string(),
  rows: z.array(
    z.object({
      id: z.string(),
      strategy: z.string().optional(),
      run_id: z.string().optional(),
      reason: z.string().nullable(),
      status: z.string(),
      config: z.record(z.string(), z.unknown()).optional(),
      objective: z.string().optional(),
      metrics: z.record(z.string(), z.number().nullable()).optional(),
      series: z
        .array(
          z.object({
            step: z.number(),
            loss: z.number().optional(),
            eval_loss: z.number().optional(),
          }),
        )
        .optional(),
      protocol: z.string().optional(),
      source: z.string().optional(),
      task_ids: z.array(z.number()).optional(),
      paired: z
        .object({
          gain_pp: z.number(),
          interval_pp: z.tuple([z.number(), z.number()]),
          better: z.number(),
          worse: z.number(),
          tied: z.number(),
          verdict: z.string(),
          bootstrap_draws: z.number(),
          bootstrap_seed: z.number(),
        })
        .optional(),
    }),
  ),
});
export type Rows = z.infer<typeof report>["rows"];

/** Render only leaf values so a one-field difference is easy to spot. */
export function flatten(value: unknown, key = ""): Record<string, string> {
  if (value && typeof value === "object" && !Array.isArray(value)) {
    return Object.fromEntries(
      Object.entries(value).flatMap(([k, v]) =>
        Object.entries(flatten(v, key ? key + "." + k : k)),
      ),
    );
  }
  return { [key]: JSON.stringify(value) ?? "—" };
}
