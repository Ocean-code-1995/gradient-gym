import { design } from "../features/evaluation/workspace/ModelPicker";
import { z } from "zod";
const num = z.number(),
  str = z.string();
const stage = z
  .looseObject({ hardware: str, timeout: str.regex(/^[1-9][0-9]*[mh]$/) })
  .nullable();
/** Validate the normalized fields used by dashboard controls, not raw YAML. */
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
    split: z.looseObject({
      validation: num,
      train: num.optional(),
      test: num.optional(),
    }),
  }),
  training: z.looseObject({
    diagnostics: z
      .object({
        mode: z.string(),
        measurements: z.array(z.string()),
        interval: num.optional(),
        sample_size: num.optional(),
        sample_seed: num.optional(),
        updates: z.boolean().optional(),
        sample_scope: z.array(str).optional(),
        scope: z.array(str).optional(),
      })
      .optional(),
    learning_rate: num,
    epochs: num,
    loss: z.looseObject({ name: str }),
    batch: z.looseObject({ per_device: num, gradient_accumulation_steps: num }),
  }),
});
export type Recipe = z.infer<typeof recipe>;
/** Load the write token, recipe presets and storage aliases from the local API. */
export const session = z.object({
  token: str,
  remote_preset: recipe,
  recipe,
  roots: z.record(str, str),
});
/** Storage alias fixed at page load; switching roots requires a new page. */
export const rootID =
  new URLSearchParams(location.search).get("root") ?? "default";
/** Build an API URL under the current origin and attach the selected root. */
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
  model_label: str.nullish(),
  comparison: z
    .object({
      reference: str,
      candidate: str,
      reference_id: str,
      candidate_id: str,
      protocol: str,
    })
    .nullish(),
  analysis_summary: z
    .object({
      source: z.enum(["aggregate", "task-level"]),
      gain: num,
      interval: z.tuple([num, num]).nullable(),
    })
    .nullish(),
  seconds: num.nullable(),
  device: str.nullable(),
  id: str,
  status: str,
  stage: str,
  name: str,
  profile: str,
  action: str,
  time: str,
  experiment_id: str.optional(),
  checkpoint_name: str.nullish(),
  training_parent: str.nullish(),
  candidate: z.boolean(),
  prepared: z.boolean(),
  error: str.nullish(),
});
/** Validate run summaries for navigation and the Experiment Explorer. */
export const jobs = z.array(job);
/** Validate a version 1 journal entry. A missing metric is not a zero reading. */
export const event = z.looseObject({
  id: num.int().positive(),
  run_id: str,
  version: z.literal(1),
  arm: z.enum(["base", "sft"]).optional(),
  running_mean: num.min(0).max(1).optional(),
  observed_at: str.optional(),
  time: str.optional(),
  kind: str.optional(),
  category: str.optional(),
  severity: str.optional(),
  duration_s: num.nonnegative().optional(),
  learning_rate: num.optional(),
  grad_norm: num.optional(),
  clip_limit: num.optional(),
  above_limit: num.optional(),
  epoch: num.optional(),
  stage: str,
  step: num.int().nonnegative().optional(),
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
  scoring: z.boolean().optional(),
  observed: num.optional(),
  submitted_at: num.optional(),
  started_at: num.optional(),
  finished_at: num.optional(),
  reason: z.literal("hardware_pending").optional(),
  environment: z.enum(["started", "ready"]).optional(),
  events_synced_at: num.optional(),
  events_degraded: z.boolean().optional(),
  effective: z
    .object({
      max_steps: num.int().positive().nullish(),
      eval_steps: num.int().positive().nullish(),
    })
    .optional(),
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
  adapter_bytes: num.optional(),
  bucket: str,
});
/** Parse run detail and action restrictions. History ordering is checked separately. */
export const run = job.extend({
  course_blocker: str.optional(),
  actions: z.object({
    resume: str.nullable(),
    evaluate: str.nullable(),
    fresh: str.nullable(),
  }),
  remote: remote.optional(),
  design: design.optional(),
  recipe,
  events: z.array(event),
  resolved: recipe.optional(),
  training: z.object({ steps: num, seconds: num, parameters: num }).optional(),
  split: z.record(str, num).optional(),
  counts: z.record(str, num).optional(),
  result: report.optional(),
});
export type Run = z.infer<typeof run>;
/** Decode inspection rows with aligned token IDs and labels supplied by the backend. */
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
/** Preserve HTTP status so callers can distinguish rejection from an uncertain start. */
export class HttpError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}
/**
 * Fetch a root-scoped resource and validate the response before returning it.
 *
 * @param body - Omit for GET; otherwise POST JSON with the session token.
 * @throws HttpError for non-success responses. Network and parsing errors propagate.
 */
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
