import { z } from "zod";
const n = z.number();
export const tensor = z.object({
  name: z.string(),
  shape: z.array(n),
  status: z.string(),
  rms: n.optional(),
  update_rms: n.optional(),
  relative_change: n.optional(),
  zero_denominator: z.boolean().optional(),
  precision: z.string().optional(),
  sample_size: n.optional(),
  sample_seed: n.optional(),
  histogram: z.array(n).length(35).optional(),
  percentiles: z.array(n).length(4).optional(),
  zeros: n.optional(),
  maximum: n.optional(),
  contribution: n.optional(),
});
export const frame = z.object({
  step: n,
  total: n,
  elapsed: n,
  dropped: n,
  interval: n,
  rows: z.array(tensor),
});
export const response = z.object({
  frames: z.array(frame),
  bytes: n.optional(),
});
export type Frame = z.infer<typeof frame>;
export type Tensor = z.infer<typeof tensor>;
export const metrics = ["rms", "maximum", "zeros", "contribution"] as const;
export type Metric = (typeof metrics)[number];
export function readings(f: Frame, key: Metric) {
  const complete = f.rows.every(
    (r) => r.status === "frozen" || r.contribution != null,
  );
  const total = f.rows.reduce((s, r) => s + (r.contribution ?? 0), 0);
  return new Map(
    f.rows.map((r) => [
      r.name,
      key === "contribution"
        ? complete && total && r.contribution != null
          ? r.contribution / total
          : undefined
        : r[key],
    ]),
  );
}
