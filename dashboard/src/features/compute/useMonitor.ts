import { snapshot } from "./monitoring/JobLogs";
import { runKey } from "../runs/useRun";
import { api, type Run } from "../../api/client";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { z } from "zod";
/**
 * Sync an active remote job every five seconds and refresh run detail after each attempt.
 * Polling observes an existing attempt; leaving the view does not stop the job.
 */
export function useMonitor(
  run: Run,
  active: boolean,
  token: string,
  diagnostics = false,
) {
  const client = useQueryClient();
  return useQuery({
    queryKey: ["monitor", ...runKey(run.id), diagnostics],
    gcTime: 0,
    enabled: active && !!run.remote,
    refetchInterval: active ? 5000 : false,
    retry: false,
    queryFn: async () => {
      try {
        return await api(
          "jobs/" + run.id + "/sync" + (diagnostics ? "?diagnostics=true" : ""),
          z.object({ state: z.string(), diagnostics: snapshot.optional() }),
          {},
          token,
        );
      } finally {
        // Provider inspection may have succeeded before event backfill failed.
        await client.invalidateQueries({ queryKey: runKey(run.id) });
      }
    },
  });
}
