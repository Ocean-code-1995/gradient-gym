import { profileSummary } from "../profiles";
import { useJobReview } from "./compute/useJobReview";
import { useState } from "react";
import YAML from "yaml";
import { type Recipe } from "../api/client";
import { InfoHint } from "../ui/InfoHint";
import { useCatalog, type Offer } from "./jobsTransport";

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
/** Select remote hardware and present the backend quote before confirmation. */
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
            <small>
              {cfg.experiment.name} / {cfg.experiment.run_name || plan.stage} ·
              Seed {cfg.experiment.seed} · {cfg.experiment.tags.join(", ")}
            </small>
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
            {phase === "start"
              ? "Submitting…"
              : plan.stage === "training"
                ? "Submit training job · paid"
                : "Confirm paid " + plan.stage}
          </button>
        </div>
      )}
    </section>
  );
}
