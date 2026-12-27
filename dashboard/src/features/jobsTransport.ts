import { effectiveProfile } from "../profiles";
import { useQuery } from "@tanstack/react-query";
import { z } from "zod";
import { api } from "../api/client";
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
export type Offer = z.infer<typeof offer>;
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
    recipe: z.record(s, z.unknown()),
    image: s,
  })
  .refine(
    (plan) => plan.stage !== "training" || !!plan.effective,
    "Missing reviewed training profile",
  );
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
