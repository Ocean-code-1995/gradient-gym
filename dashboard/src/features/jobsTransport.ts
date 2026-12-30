import { design } from "./evaluation/workspace/ModelPicker";
import { adapter } from "./training/strategies/lora/contract";
import { effectiveProfile } from "../profiles";
import { useQuery } from "@tanstack/react-query";
import { z } from "zod";
import { api, recipe } from "../api/client";
const n = z.number(),
  s = z.string();
const offer = z.object({
  sku: s,
  gpu: s,
  count: n,
  vram: n.nullable(),
  cpu: s,
  ram: s,
  storage: s,
  stock: s,
  hourly: n.nullable(),
});
/** Provider hardware with nullable memory and hourly price, not a reservation. */
export type Offer = z.infer<typeof offer>;
const savedWeights = z
  .object({
    strategy: z.literal("saved"),
    id: s.regex(/^[a-f0-9]{64}$/),
    trainable: n.int().positive(),
    total: n.int().positive(),
    policy: z.discriminatedUnion("strategy", [
      z.object({
        strategy: z.literal("spectrum"),
        top_percent: n.int().min(1).max(100),
      }),
      z.object({
        strategy: z.enum(["random", "custom", "block_range", "full"]),
      }),
    ]),
  })
  .refine((value) => value.trainable <= value.total);

export const selection = z.union([
  z.object({ strategy: z.literal("full") }),
  savedWeights,
  adapter,
]);
const catalog = z.object({
  huggingface: z.union([
    z.object({
      account: s.nullable(),
      credits: n.nullable(),
      observed: n,
      offers: z.array(offer),
    }),
    z.object({ error: s }),
  ]),
});
/**
 * Validate a time-limited approval tied to one request. Training also requires
 * the resolved profile so the user can review the actual limits.
 */
export const quote = z
  .object({
    account: s,
    credits: n,
    sku: s,
    hourly: n,
    minutes: n,
    estimate: n.nullable(),
    exposure: n,
    bucket: s,
    bytes: n,
    bundle_files: z.array(s),
    design: design.optional(),
    approval: s.min(1),
    key: s,
    source: s.nullable(),
    profile: s,
    sha256: s,
    expires: n,
    stage: z.enum(["training", "probe", "evaluation"]),
    effective: effectiveProfile.optional(),
    repo: s.nullable(),
    revision: s.optional(),
    recipe: recipe.extend({
      training: recipe.shape.training.extend({
        selection: selection.optional(),
      }),
    }),
    image: s,
  })
  .refine(
    (plan) =>
      plan.stage !== "training" ||
      (!!plan.effective && !!plan.recipe.training?.selection),
    "Missing reviewed training profile or weight selection",
  );
/**
 * Cache Hugging Face offers for one minute. Surface provider errors without
 * automatic retry or refetch on focus. Discovery never starts a machine.
 */
export function useCatalog(token: string) {
  return useQuery({
    queryKey: ["jobs-hardware"],
    queryFn: async () => {
      const result = (await api("jobs/catalog", catalog, {}, token))
        .huggingface;
      if ("error" in result) throw new Error(result.error);
      return result;
    },
    retry: false,
    staleTime: 60000,
    refetchOnWindowFocus: false,
  });
}
