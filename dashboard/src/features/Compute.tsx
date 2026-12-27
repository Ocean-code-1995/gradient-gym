import { profileSummary } from "../profiles";
import { useJobReview } from "./compute/useJobReview";
import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { z } from "zod";
import YAML from "yaml";
import { api, endpoint, type Recipe, type Run } from "../api/client";
import { InfoHint } from "../ui/InfoHint";
import { useCatalog, useMonitor, type Offer } from "./jobsTransport";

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
          max="1440"
          value={minutes}
          onChange={(e) => timeout(Number(e.target.value))}
        />
      </label>
    </div>
  );
}

function minutes(timeout: string | undefined) {
  return timeout ? parseInt(timeout) * (timeout.endsWith("h") ? 60 : 1) : 0;
}
export function Compute({
  generation = 0,
  change,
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
  const account = info.data?.account;
  const [override, setOverride] = useState<Recipe>();
  const base = override ?? config;
  const repository = base.artifacts.model?.repository ?? "";
  const output = account
    ? repository.replace(/^YOUR_USERNAME\//, account + "/")
    : repository;
  const cfg =
    base.artifacts.model && !source
      ? {
          ...base,
          artifacts: {
            ...base.artifacts,
            model: { ...base.artifacts.model, repository: output },
          },
        }
      : base;
  const { training: trainSpec, evaluation: evalSpec } = cfg.execution;
  const training = trainSpec?.hardware ?? "";
  const evaluation = evalSpec?.hardware ?? "";
  const duration = minutes(trainSpec?.timeout);
  const evalTime = minutes(evalSpec?.timeout);
  const budget = cfg.execution.budget?.max_estimated_cost_usd ?? "";
  const yaml = YAML.stringify(cfg);
  const { preview, confirm, reset, plan, busy, expired, phase, error } =
    useJobReview(cfg, profile, source, generation, token, open);
  function edit(fn: (r: Recipe) => void) {
    reset();
    if (change) change(fn);
    else {
      const next = structuredClone(base);
      fn(next);
      setOverride(next);
    }
  }
  function machine(
    stage: "training" | "evaluation",
    hardware: string,
    time: number,
  ) {
    edit((r) => {
      r.execution[stage] = {
        ...r.execution[stage],
        hardware,
        timeout: time > 999 && time % 60 === 0 ? time / 60 + "h" : time + "m",
      };
    });
  }
  const offers = info.data?.offers ?? [];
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
            reset();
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
              select={(v) => machine("training", v, duration)}
              minutes={duration}
              timeout={(v) => machine("training", training, v)}
            />
          )}
          <Machine
            title="Evaluation"
            offers={offers}
            sku={evaluation}
            select={(v) => machine("evaluation", v, evalTime)}
            minutes={evalTime}
            timeout={(v) => machine("evaluation", evaluation, v)}
          />
        </div>
        <div className="grid">
          {!source && (
            <label>
              Empty private model repository
              <input
                placeholder="username/model"
                value={output}
                onChange={(e) =>
                  edit((r) => {
                    r.artifacts.model = {
                      repository: e.target.value,
                      visibility: "private",
                    };
                  })
                }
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
              onChange={(e) =>
                edit((r) => {
                  r.execution.budget = {
                    max_estimated_cost_usd: Number(e.target.value),
                  };
                })
              }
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
        <button
          disabled={busy || !account || info.isFetching}
          onClick={() => preview("probe")}
        >
          Review 5 min probe
        </button>
      )}
      <button
        className="primary"
        disabled={busy || !account || info.isFetching}
        onClick={() => preview(source ? "evaluation" : "training")}
      >
        Review {source ? "evaluation" : "training"} cost
      </button>
      {phase === "review" && (
        <p role="status">Checking access and pinned revisions…</p>
      )}
      {error && <p role="alert">{error}</p>}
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
            One attempt · not a billing cap. Startup, billing increments and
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
          <button disabled={busy} onClick={() => reset()}>
            Back
          </button>
          <button
            className="primary"
            disabled={busy || expired}
            onClick={() => void confirm()}
          >
            {phase === "start" ? "Submitting…" : "Confirm paid " + plan.stage}
          </button>
        </div>
      )}
    </section>
  );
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
