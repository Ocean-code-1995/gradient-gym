import { endpoint } from "../transport";
import { useState } from "react";
import { z } from "zod";
import { useQuery } from "@tanstack/react-query";
import { api, sample, type Run } from "../transport";
import { Loss } from "../charts/Loss";
import { InfoHint } from "../ui/InfoHint";
const pct = (v: number) => (v * 100).toFixed(2) + "%";
function Comparison({
  result: r,
  id,
}: {
  result: NonNullable<Run["result"]>;
  id: string;
}) {
  return (
    <section>
      <header>
        <h2>
          Paired comparison <InfoHint topic="compare" />
        </h2>
        <a href={endpoint("runs/" + id + "/report")}>Export report ↗</a>
      </header>
      <div className="metrics">
        {[
          ["Base", pct(r.base)],
          ["Full SFT", pct(r.sft)],
          ["Change", r.gain_pp.toFixed(2) + " pp"],
          [
            "95% interval",
            r.interval_pp.map((v) => v.toFixed(2)).join(" … ") + " pp",
          ],
        ].map(([label, val]) => (
          <div key={label}>
            {label}
            <strong>{val}</strong>
          </div>
        ))}
      </div>
      <svg
        viewBox="0 0 440 48"
        style={{ width: "100%", maxWidth: 660 }}
        role="img"
        aria-label="Paired gain and 95 percent confidence interval in percentage points"
      >
        <path
          d="M20 24H420 M220 6V42"
          stroke="var(--sub)"
          strokeDasharray="3 4"
        />
        <line
          x1={220 + 2 * r.interval_pp[0]}
          x2={220 + 2 * r.interval_pp[1]}
          y1={24}
          y2={24}
          stroke="currentColor"
          strokeWidth={3}
        />
        <circle cx={220 + 2 * r.gain_pp} cy={24} r={5} fill="currentColor" />
      </svg>
      <p>
        <b>{r.verdict}</b> · {r.scope} · {r.tasks.length} tasks ×{" "}
        {r.protocol.attempts}{" "}
        {r.protocol.attempts === 1 ? "attempt" : "attempts"}
      </p>
      <details>
        <summary>
          {r.better} improved · {r.worse} regressed · {r.tied} tied
        </summary>
        <table>
          <thead>
            <tr>
              <th>MBPP task</th>
              <th>Base</th>
              <th>SFT</th>
              <th>Δ pp</th>
            </tr>
          </thead>
          <tbody>
            {[...r.tasks]
              .sort((a, b) => a.gain - b.gain)
              .map((t) => (
                <tr key={t.task_id}>
                  <td>{t.task_id}</td>
                  <td>{pct(t.base)}</td>
                  <td>{pct(t.sft)}</td>
                  <td>{(t.gain * 100).toFixed(2)}</td>
                </tr>
              ))}
          </tbody>
        </table>
      </details>
    </section>
  );
}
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
  const recent = <K extends "loss" | "eval_loss" | "device" | "step">(key: K) =>
    [...run.events].reverse().find((e) => e[key] != null)?.[key];
  const train = recent("loss"),
    valid = recent("eval_loss");
  return (
    <>
      <section>
        <header>
          <h2>
            {run.profile} · {run.action} / {run.stage}
          </h2>
          {active ? (
            <button
              disabled={run.remote?.cancel_pending || run.remote?.released}
              onClick={() =>
                api("runs/" + run.id + "/cancel", z.null(), {}, token)
                  .then(() => setNotice("Cancellation requested"))
                  .catch((e) => setNotice(String(e)))
              }
            >
              {run.remote ? "Cancel job" : "Cancel"}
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
        {last?.total && (
          <>
            <progress value={last.done ?? last.step ?? 0} max={last.total} />
            {last.done ?? last.step} / {last.total}
          </>
        )}
        {run.prepared && (
          <button onClick={() => setInspect(!inspect)}>Inspect labels</button>
        )}
        {run.prepared &&
          !active &&
          !run.candidate &&
          ["prepare", "baseline", "run", "resume"].includes(run.action) && (
            <button onClick={resume}>Train from prepared data</button>
          )}
        {run.training && (
          <p>
            Full SFT · {run.training.steps} updates ·{" "}
            {run.training.seconds.toFixed(1)} s ·{" "}
            {run.training.parameters.toLocaleString()} parameters
          </p>
        )}
        {run.candidate &&
          run.prepared &&
          !active &&
          run.recipe.data.split.validation > 0 && (
            <>
              <button onClick={() => retest(false)}>
                Evaluate saved weights
              </button>
              <button onClick={() => retest(true)}>Refresh both models</button>
            </>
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
      {run.result && <Comparison result={run.result} id={run.id} />}
      {(train != null ||
        (active && ["run", "resume", "training"].includes(run.action))) && (
        <section>
          <header>
            <h2>
              Loss <InfoHint topic="loss" />
            </h2>
            <span>
              <b>━ Training</b>　<span className="val">◆ Validation</span>
            </span>
          </header>
          <div className="metrics">
            <div>
              Step<strong>{recent("step") ?? "—"}</strong>
            </div>
            <div>
              Train<strong>{train?.toFixed(4) ?? "—"}</strong>
            </div>
            <div>
              Validation<strong>{valid?.toFixed(4) ?? "—"}</strong>
            </div>
            <div>
              Device<strong>{recent("device") ?? "—"}</strong>
            </div>
          </div>
          {train != null ? (
            <Loss events={run.events} theme={theme} />
          ) : (
            <p>Waiting for measured training points</p>
          )}
        </section>
      )}
      <section>
        <details>
          <summary>Event history · {run.events.length}</summary>
          <pre>{run.events.map((e) => JSON.stringify(e)).join("\n")}</pre>
        </details>
        <details>
          <summary>Recipe</summary>
          <pre>{JSON.stringify(run.resolved ?? run.recipe, null, 2)}</pre>
        </details>
      </section>
    </>
  );
}
