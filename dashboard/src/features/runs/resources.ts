import { z } from "zod";
const memory = z.object({
  used: z.number().nonnegative(),
  total: z.number().positive(),
});
const pct = z.number().min(0).max(100);
const device = z.object({
  mean_gpu: pct.nullable(),
  mean_bytes: z.number().nullable(),
  peak_bytes: z.number(),
  idle_s: z.number(),
  covered_s: z.number(),
});
export const readings = z.object({
  samples: z.array(
    z.object({
      at: z.number(),
      replica: z.string(),
      cpu: pct,
      ram: memory,
      gpus: z.array(memory.extend({ device: z.string(), utilization: pct })),
    }),
  ),
  truncated: z.boolean(),
  summary: z
    .object({
      cadence_s: z.number(),
      hosts: z.record(
        z.string(),
        z.object({
          gap_s: z.number(),
          covered_s: z.number(),
          count: z.number(),
          mean_cpu: pct.nullable(),
          peak_ram: z.number(),
          devices: z.record(z.string(), device),
        }),
      ),
    })
    .nullable(),
});
export type Samples = z.infer<typeof readings>["samples"];
export const labels = ["CPU", "RAM", "GPU", "GPU VRAM"];
export function percent(n: number | undefined | null) {
  return n == null ? "—" : n.toFixed(1) + "%";
}
export function gb(n: number | undefined | null) {
  return n == null ? "—" : (n / 1e9).toFixed(2) + " GB";
}
export function values(s: Samples[number], device: string) {
  const gpu = s.gpus.find((g) => g.device === device);
  return [
    s.cpu,
    (100 * s.ram.used) / s.ram.total,
    gpu?.utilization ?? null,
    gpu ? (100 * gpu.used) / gpu.total : null,
  ];
}
/** Insert explicit breaks when the monitor missed a sampling interval. */
export function series(rows: Samples, device: string) {
  return rows.flatMap((s, i) => {
    const previous = rows[i - 1];
    const point = [s.at * 1000, ...values(s, device)];
    return previous && s.at - previous.at > 7.5
      ? [[previous.at * 1000 + 5000, null, null, null, null], point]
      : [point];
  });
}
