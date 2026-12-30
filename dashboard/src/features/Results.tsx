import { Comparison } from "./evaluation/Comparison";
import { RunTimeline } from "./runs/RunTimeline";
import { LossPanel } from "./runs/LossPanel";
import { useState } from "react";
import { z } from "zod";
import { useQuery } from "@tanstack/react-query";
import { api, sample, type Run } from "../api/client";

import { InfoHint } from "../ui/InfoHint";
const pct = (v: number) => (v * 100).toFixed(2) + "%";
/**
 * Load examples on inspection. Cancellation acknowledges a request, not worker
 * termination; later run updates determine the final status.
 */
export function Results({
  run,
  theme,
  active,
  token,
  retest,
  resume,
}: {
  run: Run;
  theme: string;
  active: boolean;
  token: string;
  resume: () => void;
  retest: (fresh: boolean) => void;
}) {
  const [inspect, setInspect] = useState(false);
  const examples = useQuery({
    queryKey: ["inspect", run.id],
    queryFn: () => api("runs/" + run.id + "/inspect?count=10", sample),
    enabled: inspect,
  });
  const [notice, setNotice] = useState("");
  const last = run.events.at(-1);

  return (
    <>
      <section>
        <header>
          <h2>
            {run.profile} · {run.action} / {run.stage}
          </h2>
          {active ? (
            <button
              disabled={
                run.remote?.cancel_pending ||
                (run.remote?.released && !run.remote.scoring)
              }
              onClick={() =>
                api("runs/" + run.id + "/cancel", z.null(), {}, token)
                  .then(() => setNotice("Cancellation requested"))
                  .catch((e) => setNotice(String(e)))
              }
            >
              {run.remote?.scoring
                ? "Cancel scoring"
                : run.remote
                  ? "Cancel job"
                  : "Cancel"}
            </button>
          ) : (
            <b>{run.status}</b>
          )}
        </header>
        <code>{run.id}</code>
        <p>{notice}</p>
        {run.events
          .filter((e) => typeof e.reused === "string")
          .map((e) => (
            <p key={e.id}>
              Reused base from <code>{String(e.reused)}</code>
            </p>
          ))}
        {run.resolved && (
          <p>
            {run.resolved.model.name} ·{" "}
            {String(run.resolved.model.revision).slice(0, 12)}
          </p>
        )}
        {run.events
          .filter((e) => e.mean != null)
          .slice(-1)
          .map((e) => (
            <p key={e.id}>
              {e.stage} · {e.done}/{e.total} attempts · score{" "}
              {pct(Number(e.mean))} {e.done !== e.total && "(partial)"}
            </p>
          ))}
        {run.error && <p role="alert">{run.error}</p>}
        {run.profile === "smoke" && <p>Synthetic replay · no model trained</p>}
        {run.split && (
          <p>
            {run.split.train} train tasks / {run.split.validation} validation ·{" "}
            {run.counts?.train} training traces
          </p>
        )}
        {!run.design && last?.total && (
          <>
            <progress value={last.done ?? last.step ?? 0} max={last.total} />
            {last.done ?? last.step} / {last.total}
          </>
        )}
        {run.prepared && (
          <button onClick={() => setInspect(!inspect)}>Inspect labels</button>
        )}
        {run.actions.resume === null && (
          <button onClick={resume}>Train from prepared data</button>
        )}
        {run.training && (
          <p>
            SFT ·{" "}
            {String(
              (
                run.recipe.training.selection as
                  { policy?: { strategy?: string } } | undefined
              )?.policy?.strategy ?? "full",
            )}{" "}
            · {run.training.steps} updates · {run.training.seconds.toFixed(1)} s
            · {run.training.parameters.toLocaleString()} parameters
          </p>
        )}
        {run.actions.evaluate === null && (
          <button onClick={() => retest(false)}>Evaluate saved weights</button>
        )}
        {run.actions.fresh === null && (
          <button onClick={() => retest(true)}>Refresh both models</button>
        )}
        {!run.design && !active && !run.remote && run.actions.evaluate && (
          <p>Saved evaluation unavailable: {run.actions.evaluate}</p>
        )}
        {inspect && (
          <>
            <InfoHint topic="sample" />
            {examples.isFetching ? "Reading labels…" : examples.error?.message}
            {examples.data?.map((r, i) => (
              <details key={i}>
                <summary>
                  Task {r.task_id} · {r.partition} · {pct(r.fraction)}{" "}
                  supervised
                </summary>
                <pre>
                  {r.tokens
                    .map(
                      (t, k) => r.input_ids[k] + " → " + r.labels[k] + "  " + t,
                    )
                    .join("\n")}
                </pre>
              </details>
            ))}
          </>
        )}
      </section>
      {run.result && !run.analysis_summary && (
        <Comparison result={run.result} id={run.id} />
      )}
      <LossPanel run={run} active={active} theme={theme} />
      <RunTimeline events={run.events} />
      <section>
        <details>
          <summary>{run.design ? "Benchmark design" : "Recipe"}</summary>
          <pre>
            {JSON.stringify(run.design ?? run.resolved ?? run.recipe, null, 2)}
          </pre>
        </details>
      </section>
    </>
  );
}
