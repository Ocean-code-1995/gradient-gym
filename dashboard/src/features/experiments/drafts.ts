import { useQuery } from "@tanstack/react-query";
import { z } from "zod";
import { api, recipe, rootID } from "../../api/client";

export const draftSchema = z.object({
  id: z.string(),
  generation: z.number().int().nonnegative(),
  profile: z.enum(["quick", "development", "smoke"]),
  recipe,
});
export type Draft = z.infer<typeof draftSchema>;
/** Keep the versioned draft list scoped to the active storage root. */
export function useDrafts(enabled: boolean) {
  return useQuery({
    queryKey: ["drafts", rootID],
    queryFn: () => api("drafts", draftSchema.array()),
    enabled,
    gcTime: 0,
    retry: false,
  });
}
/** Ask the server for a copy of the original inputs with fresh outputs. */
export function duplicateRun(id: string, token: string) {
  return api("duplicate/" + encodeURIComponent(id), draftSchema, {}, token);
}
