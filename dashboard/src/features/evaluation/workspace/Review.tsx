import { useState } from "react";
import { hourlyRate } from "../../compute/ReviewedWeights";
import { Machine } from "../../Compute";
import { useCatalog } from "../../jobsTransport";
import { useJobReview } from "../../compute/useJobReview";
import type { Recipe } from "../../../api/client";
import type { Pair } from "./ModelPicker";

export function creditsLabel(value: number | null) {
  return value == null
    ? "Credits unavailable"
    : "$" + value.toFixed(2) + " credits";
}

export function ReviewWarning({ message }: { message: string }) {
  if (
    message !== "Install Docker for isolated evaluation" &&
    message !== "Start Docker and run docker pull python:3.11-slim"
  )
    return <p role="alert">{message}</p>;
  return (
    <div role="alert">
      <strong>Local Docker is required for scoring. No job submitted.</strong>
      <p>
        Install Docker if needed, start the Docker engine on this machine, then
        run:
      </p>
      <pre>
        <code>docker pull python:3.11-slim</code>
      </pre>
      <p>Once the image is ready, review the evaluation again.</p>
    </div>
  );
}

type Props = {
  config: Recipe;
  profile: string;
  source: string | undefined;
  pair: Pair;
  token: string;
  open: (id: string) => void;
};
function Hardware({
  token,
  config,
  edit,
}: {
  token: string;
  config: Recipe;
  edit: (r: Recipe) => void;
}) {
  const info = useCatalog(token);
  const spec = config.execution.evaluation!;
  function update(
    hardware: string,
    n: number,
    budget = config.execution.budget!.max_estimated_cost_usd,
  ) {
    const next = structuredClone(config);
    next.execution.evaluation = {
      hardware,
      timeout: n > 999 && n % 60 === 0 ? n / 60 + "h" : n + "m",
    };
    next.execution.budget = { max_estimated_cost_usd: budget };
    edit(next);
  }
  const minutes =
    parseInt(spec.timeout) * (spec.timeout.endsWith("h") ? 60 : 1);
  return (
    <>
      <button onClick={() => void info.refetch()}>Refresh GPUs</button>
      <p>
        {info.error?.message ??
          (info.data
            ? info.data.account + " · " + creditsLabel(info.data.credits)
            : "Loading GPU offers…")}
      </p>
      <div className="grid">
        <Machine
          title="Evaluation"
          offers={info.data?.offers ?? []}
          sku={spec.hardware}
          minutes={minutes}
          select={(s) => update(s, minutes)}
          timeout={(n) => update(spec.hardware, n)}
        />
        <label>
          Maximum timeout estimate (USD)
          <input
            type="number"
            min="0.01"
            step="0.1"
            value={config.execution.budget?.max_estimated_cost_usd}
            onChange={(e) =>
              update(spec.hardware, minutes, Number(e.target.value))
            }
          />
        </label>
      </div>
    </>
  );
}
/** Reuse guarded submission and an explicit second click for both providers. */
export function Review({ config, profile, source, pair, token, open }: Props) {
  const [previews, retain] = useState(false);
  const [cfg, edit] = useState(config);
  const remote = cfg.execution.provider === "huggingface";
  const { plan, busy, error, expired, preview, confirm, reset } = useJobReview(
    cfg,
    profile,
    source,
    0,
    token,
    open,
    { ...pair, previews },
  );
  const d = plan?.design;
  return (
    <>
      {remote && <Hardware token={token} config={cfg} edit={edit} />}
      <p>
        Private answers are temporarily cached for scoring. Successful scoring
        clears the cache; failed scoring can be retried locally for up to 24
        hours. Owned private Hub staging is cleaned up after verified handoff.
      </p>
      <label>
        <input
          type="checkbox"
          disabled={busy || !!plan}
          checked={previews}
          onChange={(e) => retain(e.target.checked)}
        />{" "}
        Keep private answer previews locally for 24 hours (4 KiB per new answer,
        separate from recovery data)
      </label>
      {error && <ReviewWarning message={error} />}
      {!plan ? (
        <button
          className="primary"
          disabled={busy}
          onClick={() => void preview("evaluation")}
        >
          {busy
            ? "Waiting…"
            : remote
              ? "Review evaluation cost"
              : "Review local evaluation"}
        </button>
      ) : (
        d && (
          <section aria-label="Review">
            <h3>4 · Review evaluation</h3>
            <p>
              {d.previews
                ? "Private previews enabled · expires after 24 hours"
                : "Answer previews off"}
            </p>
            <p>
              {d.reference.label} · {d.reference.revision.slice(0, 12)} →{" "}
              {d.candidate.label} · {d.candidate.revision.slice(0, 12)}
            </p>
            <p>
              {d.classification === "matched"
                ? "Matched lineage"
                : "Exploratory · do not attribute differences to training alone"}{" "}
              · {d.protocol.ids.length} tasks × {d.protocol.attempts} attempts ·{" "}
              {d.reuse ? "Verified reference reused" : "Both models"} ·{" "}
              {d.protocol.hardware}
            </p>
            {remote && "hourly" in plan && (
              <>
                <strong>
                  {plan.account} · {hourlyRate(plan.hourly)} · {plan.minutes}{" "}
                  min · ${plan.exposure.toFixed(4)} estimated exposure
                </strong>
                <p>
                  One paid job, not a billing cap. Generated answers staged in
                  private bucket {plan.bucket}. Local Docker scores after sync.
                </p>
              </>
            )}
            <details>
              <summary>Protocol and revisions</summary>
              <pre>{JSON.stringify(d, null, 2)}</pre>
            </details>
            <button disabled={busy} onClick={reset}>
              Back
            </button>
            {expired ? (
              <p role="alert">Review expired. Go back to refresh.</p>
            ) : (
              <button
                className="primary"
                disabled={busy}
                onClick={() => void confirm()}
              >
                {remote ? "Confirm paid evaluation" : "Start local evaluation"}
              </button>
            )}
          </section>
        )
      )}
    </>
  );
}
