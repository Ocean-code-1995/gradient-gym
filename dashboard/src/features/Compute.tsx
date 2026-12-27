import { profileSummary } from "../profiles";
import { useEffect, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { z } from "zod";
import YAML from "yaml";
import { api, endpoint, type Recipe, type Run } from "../transport";
import { InfoHint } from "../ui/InfoHint";
import { quote, useCatalog, useMonitor, type Offer } from "./jobsTransport";

type Props = { token: string; open: (id: string) => void };
function Machine({
  title,
  offers,
  sku,
  select,
  minutes,
  timeout,
}: {
  title: string;
  offers: Offer[];
  sku: string;
  select: (value: string) => void;
  minutes: number;
  timeout: (value: number) => void;
}) {
  const selected = offers.find((x) => x.sku === sku);
  return (
    <div>
      <label>
        {title} GPU
        <select value={sku} onChange={(e) => select(e.target.value)}>
          {!selected && <option value={sku}>{sku} · not quoted</option>}
          {offers.map((x) => (
            <option
              key={x.sku}
              value={x.sku}
              disabled={
                x.count !== 1 ||
                !x.hourly ||
                !["low", "available"].includes(x.stock)
              }
            >
              {x.sku} · {x.gpu} · {x.vram ?? "?"} GB ·{" "}
              {x.hourly === null
                ? "unpriced"
                : "$" + x.hourly.toFixed(3) + "/h"}{" "}
              · {x.stock}
            </option>
          ))}
        </select>
      </label>
      {selected && (
        <p>
          {selected.cpu} · {selected.ram} RAM · {selected.storage} disk ·{" "}
          {selected.vram === null
            ? "Unknown fit"
            : selected.vram < (title === "Training" ? 40 : 24)
              ? "Insufficient VRAM"
              : "Estimated fit · not verified"}
        </p>
      )}
      <label>
        {title} timeout (min)
        <input
          type="number"
          min="1"
          max="999"
          value={minutes}
          onChange={(e) => timeout(Number(e.target.value))}
        />
      </label>
    </div>
  );
}

const settings = z.object({
  execution: z.object({
    evaluation: z.object({ hardware: z.string(), timeout: z.string() }),
    budget: z.object({ max_estimated_cost_usd: z.number() }),
  }),
});
export function Compute({
  token,
  open,
  config,
  profile,
  source,
}: {
  config: Recipe;
  profile: string;
  generation?: number;
  change?: (fn: (r: Recipe) => void) => void;
  source?: string;
} & Props) {
  const info = useCatalog(token);
  const defaults = settings.safeParse(config).data?.execution;
  const [training, train] = useState("a100-large");
  const [evaluation, evaluate] = useState(
    defaults?.evaluation.hardware ?? "l4x1",
  );
  const [duration, setDuration] = useState(30);
  const limit = defaults?.evaluation.timeout ?? "60m";
  const [evalTime, setEvalTime] = useState(
    parseInt(limit) * (limit.endsWith("h") ? 60 : 1),
  );
  const [budget, setBudget] = useState(
    defaults?.budget.max_estimated_cost_usd ?? 3,
  );
  const [repo, setRepo] = useState<string>();
  const account = info.data?.account;
  const output = repo ?? (account ? account + "/qwen3-1.7b-mbpp-sft" : "");
  const cfg = {
    ...config,
    execution: {
      ...(source
        ? settingsExecution(config)
        : {
            provider: "huggingface",
            device: "auto",
            require_gpu: true,
            training: { hardware: training, timeout: duration + "m" },
          }),
      evaluation: { hardware: evaluation, timeout: evalTime + "m" },
      budget: { max_estimated_cost_usd: budget },
    },
    ...(source
      ? {}
      : {
          artifacts: {
            ...config.artifacts,
            save: {
              ...config.artifacts.save,
              prepared_dataset: false,
              checkpoints: true,
            },
            model: { repository: output, visibility: "private" },
          },
          evaluation: { protocol: "hf_training_agents_fundamentals" },
        }),
  };
  const yaml = YAML.stringify(cfg);
  const review = useMutation({
    mutationFn: async (stage: string) => {
      const request = {
        stage,
        recipe: cfg,
        profile,
        source,
        key: crypto.randomUUID().replaceAll("-", ""),
        issued: Math.floor(Date.now() / 1000),
      };
      const result = await api("jobs/review", quote, request, token);
      return { request, result, yaml };
    },
  });
  const confirm = useMutation({
    mutationFn: async () => {
      if (!review.data || review.data.yaml !== yaml)
        throw Error("Settings changed. Review again.");
      const { request, result } = review.data;
      if (Date.now() >= result.expires * 1000)
        throw Error("Quote expired. Review again.");
      return api(
        "jobs/start",
        z.object({ id: z.string() }),
        { request, approval: result.approval },
        token,
      );
    },
    onSuccess: (r) => open(r.id),
  });
  const plan = review.data?.yaml === yaml ? review.data.result : undefined;
  const deadline = plan?.expires;
  const [expiredAt, setExpiredAt] = useState<number>();
  useEffect(() => {
    if (!deadline) return;
    const timer = setTimeout(
      () => setExpiredAt(deadline),
      Math.max(0, deadline * 1000 - Date.now()),
    );
    return () => clearTimeout(timer);
  }, [deadline]);
  const expired =
    !!deadline && (expiredAt === deadline || Date.now() >= deadline * 1000);
  const busy = review.isPending || confirm.isPending;
  const offers = info.data?.offers ?? [];
  function preview(stage: string) {
    confirm.reset();
    review.reset();
    review.mutate(stage);
  }
  return (
    <section className="compute">
      <header>
        <h2>
          {source ? "Fundamentals evaluation" : "Hugging Face Jobs"}{" "}
          <InfoHint topic="jobs" />
        </h2>
        <button
          disabled={busy || info.isFetching}
          onClick={() => {
            review.reset();
            void info.refetch();
          }}
        >
          {info.isFetching ? "Fetching…" : "Refresh GPUs"}
        </button>
      </header>
      <p>
        {account ?? "Not connected · run hf auth login"} · Credits{" "}
        {info.data?.credits == null
          ? "unknown"
          : "$" + info.data.credits.toFixed(2)}{" "}
        {info.data &&
          " · Updated " +
            new Date(info.data.observed * 1000).toLocaleTimeString()}
      </p>
      {info.error && <p role="alert">{info.error.message}</p>}
      <fieldset disabled={busy}>
        <div className="grid">
          {!source && (
            <Machine
              title="Training"
              offers={offers}
              sku={training}
              select={train}
              minutes={duration}
              timeout={setDuration}
            />
          )}
          <Machine
            title="Evaluation"
            offers={offers}
            sku={evaluation}
            select={evaluate}
            minutes={evalTime}
            timeout={setEvalTime}
          />
        </div>
        <div className="grid">
          {!source && (
            <label>
              Empty private model repository
              <input
                placeholder="username/model"
                value={output}
                onChange={(e) => setRepo(e.target.value)}
              />
            </label>
          )}
          <label>
            Maximum timeout estimate per job (USD)
            <input
              type="number"
              min={0.01}
              step="0.01"
              value={budget}
              onChange={(e) => setBudget(Number(e.target.value))}
            />
          </label>
        </div>
      </fieldset>
      <p>
        {source
          ? "Fresh base, then saved model · 257 tasks × 3 samples each. No retraining."
          : "One training job only. Evaluation is separate. Private weights retained; prepared traces stay on the worker. Set GG_HF_MODEL_TOKEN on the backend for upload."}
      </p>
      <details>
        <summary>Remote YAML and CLI</summary>
        <pre>{yaml}</pre>
        <a
          download="remote.yaml"
          href={"data:text/yaml;charset=utf-8," + encodeURIComponent(yaml)}
        >
          Export remote YAML
        </a>
        <p>
          <code>
            gradient-gym jobs review{" "}
            {source
              ? source +
                " --stage evaluation --hardware " +
                evaluation +
                " --timeout " +
                evalTime +
                "m"
              : "remote.yaml --profile " + profile}
          </code>
        </p>
      </details>
      {!source && (
        <button disabled={busy || !account} onClick={() => preview("probe")}>
          Review 5 min probe
        </button>
      )}
      <button
        className="primary"
        disabled={busy || !account}
        onClick={() => preview(source ? "evaluation" : "training")}
      >
        Review {source ? "evaluation" : "training"} cost
      </button>
      {review.isPending && (
        <p role="status">Checking access and pinned revisions…</p>
      )}
      {(review.error || confirm.error) && (
        <p role="alert">{review.error?.message ?? confirm.error?.message}</p>
      )}
      {plan && (
        <div className="quote">
          <h2>
            Review {plan.stage} only · {plan.account}
          </h2>
          {plan.effective && (
            <p>{profileSummary(plan.effective, plan.stage)}</p>
          )}
          <div className="metrics">
            <div>
              GPU<strong>{plan.sku}</strong>
            </div>
            <div>
              Rate<strong>${plan.hourly.toFixed(3)}/h</strong>
            </div>
            <div>
              Course estimate
              <strong>
                {plan.estimate === null
                  ? "Unknown"
                  : "$" + plan.estimate.toFixed(3)}
              </strong>
            </div>
            <div>
              {plan.minutes} min exposure
              <strong>${plan.exposure.toFixed(4)}</strong>
            </div>
          </div>
          <p>
            One attempt · not a billing cap. Startup, minute rounding and
            retained private storage may add cost. Expires{" "}
            {new Date(plan.expires * 1000).toLocaleTimeString()}.
          </p>
          {plan.repo && (
            <code>
              {plan.repo} · private {plan.revision}
            </code>
          )}
          <details>
            <summary>
              Deployment · {(plan.bytes / 1024).toFixed(0)} KiB · {plan.bucket}
            </summary>
            <pre>
              {[
                plan.image,
                plan.sha256,
                ...plan.bundle_files,
                YAML.stringify(plan.recipe),
              ].join("\n")}
            </pre>
          </details>
          {expired && <p role="alert">Quote expired. Review again.</p>}
          <button disabled={busy} onClick={() => review.reset()}>
            Back
          </button>
          <button
            className="primary"
            disabled={busy || expired || confirm.isError}
            onClick={() => confirm.mutate()}
          >
            {confirm.isPending ? "Submitting…" : "Confirm paid " + plan.stage}
          </button>
        </div>
      )}
    </section>
  );
}

function settingsExecution(config: Recipe) {
  return z.record(z.string(), z.unknown()).parse(config.execution);
}

export function RemoteRun({
  run,
  active,
  token,
  open,
}: { run: Run; active: boolean } & Props) {
  const monitor = useMonitor(run, active, token);
  const [evaluate, show] = useState(false);
  const download = useMutation({
    mutationFn: () =>
      api(
        "jobs/" + run.id + "/download",
        z.object({ path: z.string() }),
        {},
        token,
      ),
  });
  const remote = run.remote;
  if (!remote) return null;
  const recent = [...run.events].reverse();
  const last = recent.find((e) => e.device);
  const lr = recent.find(
    (e) => typeof e.learning_rate === "number",
  )?.learning_rate;
  const throughput = recent.find(
    (e) => typeof e.train_samples_per_second === "number",
  )?.train_samples_per_second;
  return (
    <>
      <section>
        <header>
          <h2>
            {remote.gpu} · {remote.stage}
          </h2>
          {remote.job_id && (
            <a
              href={
                "https://huggingface.co/jobs/" +
                remote.account +
                "/" +
                remote.job_id
              }
              target="_blank"
              rel="noreferrer"
            >
              Open HF job ↗
            </a>
          )}
        </header>
        <p role="status">
          {remote.cancel_pending ? "Cancellation pending" : remote.state} ·{" "}
          {remote.released
            ? "Provider terminal"
            : active
              ? "Monitoring"
              : "Stopped"}{" "}
          · {remote.minutes} min timeout · ${remote.exposure.toFixed(4)} timeout
          estimate
        </p>
        {remote.elapsed_seconds != null && (
          <p>
            Elapsed {Math.floor(remote.elapsed_seconds / 60)}m{" "}
            {remote.elapsed_seconds % 60}s · runtime estimate $
            {(
              (Math.ceil(remote.elapsed_seconds / 60) * remote.hourly) /
              60
            ).toFixed(3)}{" "}
            · not billed cost
          </p>
        )}
        {monitor.error && (
          <p role="alert">
            Sync interrupted. Job may still be running. {monitor.error.message}
          </p>
        )}
        {remote.observed && (
          <p>
            Last sync {new Date(remote.observed * 1000).toLocaleTimeString()} ·{" "}
            {last?.device ?? "Waiting for device"}{" "}
            {String(last?.precision ?? "")}
          </p>
        )}
        {typeof lr === "number" && <p>Learning rate {lr.toExponential(3)}</p>}
        {typeof throughput === "number" && (
          <p>{throughput.toFixed(2)} training samples/s</p>
        )}
        {!run.recipe.data.split.validation && (
          <p>No validation series · 100% training</p>
        )}
        {active && (
          <button
            disabled={monitor.isFetching}
            onClick={() => void monitor.refetch()}
          >
            Sync now
          </button>
        )}
        {remote.scores && (
          <div className="metrics">
            <div>
              Base<strong>{(remote.scores.base * 100).toFixed(2)}%</strong>
            </div>
            <div>
              Full SFT<strong>{(remote.scores.sft * 100).toFixed(2)}%</strong>
            </div>
            <div>
              Gain
              <strong>
                {((remote.scores.sft - remote.scores.base) * 100).toFixed(2)} pp
              </strong>
            </div>
          </div>
        )}
        {remote.comparison && (
          <>
            <p>
              <code>{remote.comparison}</code>
            </p>
            <a href={endpoint("runs/" + run.id + "/report")}>
              Export course report
            </a>
          </>
        )}
        {remote.stage === "training" &&
          run.status === "succeeded" &&
          remote.revision && (
            <>
              <p>
                <a
                  href={
                    "https://huggingface.co/" +
                    remote.repo +
                    "/tree/" +
                    remote.revision
                  }
                >
                  Verified private checkpoint ↗
                </a>{" "}
                · <code>{remote.revision}</code>
              </p>
              <button
                disabled={download.isPending || download.isSuccess}
                onClick={() => download.mutate()}
              >
                {download.isPending ? "Downloading…" : "Download locally"} ·{" "}
                {((remote.size ?? 0) / 1e9).toFixed(2)} GB
              </button>
              <button className="primary" onClick={() => show(!evaluate)}>
                Review evaluation
              </button>
              {download.error && <p role="alert">{download.error.message}</p>}
              {download.data && <p>{download.data.path}</p>}
            </>
          )}
        <details>
          <summary>Job events and private storage</summary>
          <code>{remote.bucket}</code>
          <pre>{run.events.map((e) => JSON.stringify(e)).join("\n")}</pre>
        </details>
      </section>
      {evaluate && (
        <Compute
          config={run.recipe}
          profile={run.profile}
          open={open}
          token={token}
          source={run.id}
        />
      )}
    </>
  );
}
