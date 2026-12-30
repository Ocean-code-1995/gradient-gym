import { z } from "zod";
const positive = z.number().int().positive();
export const adapter = z.object({
  strategy: z.literal("lora"),
  rank: positive,
  alpha: positive,
  dropout: z.number().min(0).lt(1),
  bias: z.literal("none"),
  fingerprint: z
    .string()
    .regex(/^[0-9a-f]{64}$/)
    .nullish(),
  targets: z.object({
    families: z.array(z.string()).nullish(),
    blocks: z.union([z.literal("all"), z.array(z.number().int())]).optional(),
    paths: z.array(z.string()).nullish(),
  }),
});
export type Adapter = z.infer<typeof adapter>;
export const projection = z.object({
  name: z.string(),
  shape: z.tuple([positive, positive]),
  family: z.string(),
  block: z.number().int().nonnegative(),
});
export type Projection = z.infer<typeof projection>;
export const budget = z.object({
  version: z.literal(1),
  fingerprint: z.string().regex(/^[0-9a-f]{64}$/),
  total: positive,
  trainable: positive,
  modules: z.array(projection).min(1),
  shapes: z.record(z.string(), projection.shape.shape),
});
export const balanced: Adapter = {
  strategy: "lora",
  rank: 16,
  alpha: 32,
  dropout: 0.05,
  bias: "none",
  targets: {
    families: ["q_proj", "k_proj", "v_proj", "o_proj"],
    blocks: "all",
  },
};
