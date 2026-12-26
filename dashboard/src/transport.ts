import { z } from "zod";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
const num = z.number(),
  str = z.string();
export const recipe = z.looseObject({
  experiment: z.looseObject({ name: str }),
  model: z.looseObject({ name: str }),
  data: z.looseObject({
    dataset: str,
    split: z.looseObject({ validation: num }),
  }),
  training: z.looseObject({
    learning_rate: num,
    epochs: num,
    loss: z.looseObject({ name: str }),
    batch: z.looseObject({ per_device: num, gradient_accumulation_steps: num }),
  }),
});
export type Recipe = z.infer<typeof recipe>;
export const session = z.object({ token: str, recipe });
const job = z.object({
  id: str,
  status: str,
  stage: str,
  name: str,
  profile: str,
  action: str,
  time: str,
  candidate: z.boolean(),
  prepared: z.boolean(),
  error: str.nullish(),
});
export const jobs = z.array(job);
const event = z.looseObject({
  id: num,
  version: z.literal(1),
  stage: str,
  step: num.optional(),
  loss: num.optional(),
  eval_loss: num.optional(),
  device: str.optional(),
  total: num.optional(),
  done: num.optional(),
});
const report = z.object({
  base: num,
  sft: num,
  gain_pp: num,
  interval_pp: z.tuple([num, num]),
  better: num,
  worse: num,
  tied: num,
  verdict: str,
  scope: str,
  tasks: z.array(z.object({ task_id: num, base: num, sft: num, gain: num })),
  protocol: z.object({ attempts: num }),
});
const run = job.extend({
  recipe,
  events: z.array(event),
  resolved: recipe.optional(),
  training: z.object({ steps: num, seconds: num, parameters: num }).optional(),
  split: z.record(str, num).optional(),
  counts: z.record(str, num).optional(),
  result: report.optional(),
});
export type Run = z.infer<typeof run>;
export const sample = z.array(
  z.object({
    task_id: num,
    partition: str,
    tokens: z.array(str),
    labels: z.array(num),
    input_ids: z.array(num),
    fraction: num,
  }),
);
export async function api<T>(
  url: string,
  schema: z.ZodType<T>,
  body?: unknown,
  token = "",
): Promise<T> {
  const res = await fetch(
    "/api/" + url,
    body === undefined
      ? {}
      : {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-GG": token },
          body: JSON.stringify(body),
        },
  );
  if (!res.ok) throw new Error((await res.text()).slice(0, 600));
  return schema.parse(await res.json());
}
export function useRun(id: string) {
  const client = useQueryClient();
  const [stale, setStale] = useState(false);
  const query = useQuery({
    queryKey: ["run", id],
    queryFn: () => api("runs/" + id, run),
    enabled: !!id,
    refetchInterval: stale ? 2000 : false,
  });
  const active = ["queued", "running"].includes(query.data?.status ?? "");
  useEffect(() => {
    setStale(false);
    if (!active) return;
    const stream = new EventSource("/api/runs/" + id + "/stream");
    stream.onerror = () => setStale(true);
    stream.onopen = () => setStale(false);
    stream.onmessage = (e) => {
      const row = event.safeParse(JSON.parse(e.data));
      if (!row.success) {
        setStale(true);
        stream.close();
        return;
      }
      client.setQueryData<Run>(["run", id], (old) => {
        if (!old || old.events.some((x) => x.id === row.data.id)) return old;
        return {
          ...old,
          stage: row.data.stage,
          events: [...old.events, row.data],
        };
      });
      if (row.data.status) {
        void client.invalidateQueries({ queryKey: ["run", id] });
        void client.invalidateQueries({ queryKey: ["jobs"] });
      }
    };
    return () => stream.close();
  }, [id, active, client]);
  return { ...query, stale, active };
}
