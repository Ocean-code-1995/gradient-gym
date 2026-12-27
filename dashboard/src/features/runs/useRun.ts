import { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api, endpoint, run, rootID, type Run } from "../../api/client";
import { reconcile, historySnapshot } from "./events";

/** Scope detail cache updates to one storage root and run. */
export const runKey = (id: string) => ["run", rootID, id] as const;

/**
 * Load history and stream active runs from the last cached event ID.
 * On gaps or transport errors, refresh history and reconnect from that cursor.
 * Stale means the stream is disconnected, not that training stopped. Switching
 * runs or leaving the view closes the stream and cancels the retry timer.
 */
export function useRun(id: string) {
  const client = useQueryClient();
  const [staleId, mark] = useState<string>();
  const stale = !!id && staleId === id;
  const query = useQuery({
    queryKey: runKey(id),
    queryFn: async () => {
      const snapshot = await api("runs/" + id, run);
      return historySnapshot(
        id,
        snapshot,
        client.getQueryData<Run>(runKey(id)),
      );
    },
    enabled: !!id,
    refetchInterval: stale ? 2000 : false,
  });
  const active = ["queued", "running"].includes(query.data?.status ?? "");
  useEffect(() => {
    mark(undefined);
    if (!active) return;
    const key = runKey(id);
    let closed = false;
    let stream: EventSource | undefined;
    let retry: ReturnType<typeof setTimeout> | undefined;
    function connect() {
      if (closed) return;
      const current = client.getQueryData<Run>(key);
      if (!current || !["queued", "running"].includes(current.status)) return;
      const url = new URL(endpoint("runs/" + id + "/stream"));
      url.searchParams.set("after", String(current.events.at(-1)?.id ?? 0));
      const source = new EventSource(url.toString());
      stream = source;
      function restore() {
        if (stream !== source || closed) return;
        stream = undefined;
        source.close();
        mark(id);
        void client.invalidateQueries({ queryKey: key }).then(() => {
          if (!closed) retry = setTimeout(connect, 1000);
        });
      }
      source.onerror = restore;
      source.onopen = () => {
        if (!closed && stream === source) mark(undefined);
      };
      source.onmessage = (e) => {
        if (closed || stream !== source) return;
        const previous = client.getQueryData<Run>(key);
        if (!previous) return;
        const next = reconcile(previous, e.data);
        if (!next) {
          restore();
          return;
        }
        if (next === previous) return;
        client.setQueryData(key, next);
        if (next.events.at(-1)?.status) {
          void client.invalidateQueries({ queryKey: key });
          void client.invalidateQueries({ queryKey: ["jobs"] });
        }
      };
    }
    connect();
    return () => {
      closed = true;
      clearTimeout(retry);
      stream?.close();
    };
  }, [id, active, client]);
  return { ...query, active, stale: active && stale };
}
