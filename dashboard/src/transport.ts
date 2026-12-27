import { z } from "zod";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
const num = z.number(),
  str = z.string();
const stage = z
  .looseObject({ hardware: str, timeout: str.regex(/^[1-9][0-9]*[mh]$/) })
  .nullable();
export const recipe = z.looseObject({
  execution: z.looseObject({
    provider: z.enum(["local", "huggingface"]),
    device: z.enum(["auto", "mps", "cuda", "cpu"]),
    require_gpu: z.boolean(),
    training: stage,
    evaluation: stage,
    budget: z.object({ max_estimated_cost_usd: num }).nullable(),
  }),
  evaluation: z.object({ protocol: str }).nullable(),
  experiment: z.looseObject({
    name: str,
    run_name: str.nullable(),
    tags: z.array(str),
    seed: num,
  }),
  artifacts: z.looseObject({
    output_dir: str.nullable(),
    model: z
      .object({ repository: str, visibility: z.literal("private") })
      .nullable(),
    save: z.looseObject({
      checkpoints: z.boolean(),
      prepared_dataset: z.boolean(),
    }),
  }),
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
export const session = z.object({
  token: str,
  remote_preset: recipe,
  recipe,
  roots: z.record(str, str),
});
export const rootID =
  new URLSearchParams(location.search).get("root") ?? "default";
export function endpoint(path: string) {
  const url = new URL("/api/" + path, location.origin);
  url.searchParams.set("root", rootID);
  return url.toString();
}
const job = z.object({
  created: str,
  label: str,
  method: str,
  tags: z.array(str),
  source: str.nullable(),
  protocol: str.nullable(),
  score: num.nullable(),
  seconds: num.nullable(),
  device: str.nullable(),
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
  id: num.int().positive(),
  run_id: str,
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
const remote = z.object({
  account: str,
  job_id: str.nullable(),
  state: str,
  cancel_pending: z.boolean(),
  released: z.boolean(),
  observed: num.optional(),
  repo: str.nullable(),
  revision: str.optional(),
  stage: z.enum(["training", "evaluation", "probe"]),
  sku: str,
  gpu: str,
  minutes: num,
  hourly: num,
  exposure: num,
  comparison: str.optional(),
  scores: z.object({ base: num, sft: num }).optional(),
  elapsed_seconds: num.optional(),
  size: num.optional(),
  bucket: str,
});
const run = job.extend({
  actions: z.object({
    resume: str.nullable(),
    evaluate: str.nullable(),
    fresh: str.nullable(),
  }),
  remote: remote.optional(),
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
export class HttpError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}
export async function api<T>(
  url: string,
  schema: z.ZodType<T>,
  body?: unknown,
  token = "",
): Promise<T> {
  const res = await fetch(
    endpoint(url),
    body === undefined
      ? {}
      : {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-GG": token },
          body: JSON.stringify(body),
        },
  );
  if (!res.ok)
    throw new HttpError(res.status, (await res.text()).slice(0, 600));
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
    const url = new URL(endpoint("runs/" + id + "/stream"));
    url.searchParams.set(
      "after",
      String(client.getQueryData<Run>(["run", id])?.events.at(-1)?.id ?? 0),
    );
    const stream = new EventSource(url.toString());
    let closed = false;
    stream.onerror = () => {
      if (!closed) setStale(true);
    };
    stream.onopen = () => {
      if (!closed) setStale(false);
    };
    stream.onmessage = (e) => {
      if (closed) return;
      let raw: unknown;
      try {
        raw = JSON.parse(e.data);
      } catch {
        raw = null;
      }
      const row = event.safeParse(raw);
      if (!row.success || row.data.run_id !== id) {
        closed = true;
        setStale(true);
        stream.close();
        void client.invalidateQueries({ queryKey: ["run", id] });
        return;
      }
      const current = client.getQueryData<Run>(["run", id]);
      if (row.data.id > (current?.events.at(-1)?.id ?? 0) + 1) {
        setStale(true);
        void client.invalidateQueries({ queryKey: ["run", id] });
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
    return () => {
      closed = true;
      stream.close();
    };
  }, [id, active, client]);
  return { ...query, stale, active };
}
