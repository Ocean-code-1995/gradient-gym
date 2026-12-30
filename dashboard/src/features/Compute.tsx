import { trainingSnapshot } from "./training/identity/runNaming";
import { ReviewStep, type EditStep } from "./training/steps/ReviewStep";
import { useLayoutEffect } from "react";
import { hourlyRate } from "./compute/ReviewedWeights";
import { Destination } from "./compute/Destination";
import { profileSummary } from "../profiles";
import { useJobReview } from "./compute/useJobReview";
import { useState } from "react";
import YAML from "yaml";
import { type Recipe } from "../api/client";
import { InfoHint } from "../ui/InfoHint";
import { useCatalog, type Offer } from "./jobsTransport";

type Props = { token: string; open: (id: string) => void };
/** Choose a provider offer and timeout without reserving hardware. */
export function Machine({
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
              {x.hourly === null ? "unpriced" : hourlyRate(x.hourly)} ·{" "}
              {x.stock}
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
  reviewing,
  onReview,
  onEdit,
  identityBlocked = false,
  blocked = false,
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
  reviewing?: boolean;
  onReview?: () => void;
  onEdit?: EditStep;
  identityBlocked?: boolean;
  blocked?: boolean;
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
  const yaml = YAML.stringify(source ? cfg : trainingSnapshot(cfg));
  const { preview, confirm, reset, plan, busy, expired, phase, error } =
    useJobReview(cfg, profile, source, generation, token, open);
  useLayoutEffect(() => {
    if (plan) onReview?.();
    else if (reviewing) onEdit?.("Compute");
  }, [plan, onReview, reviewing, onEdit]);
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
  const unavailable = !!info.error || info.data?.credits === 0;
  return (
    <section className="compute">
      <div hidden={!!onEdit && !!plan}>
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
        {info.data?.credits === 0 && (
          <p role="alert">
            No credits available. Refresh GPUs after updating billing.
          </p>
        )}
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
            {(source || cfg.evaluation) && (
              <Machine
                title="Evaluation"
                offers={offers}
                sku={evaluation}
                select={(v) => machine("evaluation", v, evalTime)}
                minutes={evalTime}
                timeout={(v) => machine("evaluation", evaluation, v)}
              />
            )}
          </div>
          <div className="grid">
            {!source && (
              <Destination
                key={account ?? ""}
                label={String(cfg.artifacts.checkpoint_name ?? "")}
                generation={generation ?? 0}
                output={output.endsWith("/choose-new-output") ? "" : output}
                account={account ?? ""}
                token={token}
                edit={(v) =>
                  edit((r) => {
                    r.artifacts.model = v
                      ? { repository: v, visibility: "private" }
                      : null;
                  })
                }
              />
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
        {!source && (!output || output.endsWith("/choose-new-output")) && (
          <p>
            Choose an empty private destination before cost review. You can save
            the draft now.
          </p>
        )}
        <details>
          <summary>Remote YAML and CLI</summary>
          {identityBlocked ? (
            <p>Choose a valid experiment and run name before export.</p>
          ) : (
            <>
              <pre>{yaml}</pre>
              <a
                download="remote.yaml"
                href={
                  "data:text/yaml;charset=utf-8," + encodeURIComponent(yaml)
                }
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
            </>
          )}
        </details>
        {!source && (
          <button
            disabled={
              identityBlocked ||
              busy ||
              unavailable ||
              !account ||
              info.isFetching
            }
            onClick={() => preview("probe")}
          >
            Review 5 min probe
          </button>
        )}
        <button
          className="primary"
          disabled={
            busy ||
            !account ||
            info.isFetching ||
            unavailable ||
            identityBlocked ||
            blocked ||
            (!source && (!output || output.endsWith("/choose-new-output")))
          }
          onClick={() => preview(source ? "evaluation" : "training")}
        >
          Review {source ? "evaluation" : "training"} cost
        </button>
        {phase === "review" && (
          <p role="status">Checking access and pinned revisions…</p>
        )}
      </div>
      {error && <p role="alert">{error}</p>}
      {plan && "hourly" in plan && (
        <div className="quote">
          <h2>
            Review {plan.stage} only · {plan.account}
          </h2>
          {plan.stage === "training" && (
            <ReviewStep
              config={plan.recipe}
              edit={
                onEdit && !busy
                  ? (step) => {
                      reset();
                      onEdit(step);
                    }
                  : undefined
              }
            />
          )}
          {plan.effective && (
            <p>{profileSummary(plan.effective, plan.stage)}</p>
          )}
          <div className="metrics">
            <div>
              GPU<strong>{plan.sku}</strong>
            </div>
            <div>
              Rate<strong>{hourlyRate(plan.hourly)}</strong>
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
          <button
            disabled={busy}
            onClick={() => {
              reset();
              onEdit?.("Compute");
            }}
          >
            Back
          </button>
          <button
            className="primary"
            disabled={
              identityBlocked ||
              busy ||
              expired ||
              (blocked && plan.stage === "training")
            }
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
