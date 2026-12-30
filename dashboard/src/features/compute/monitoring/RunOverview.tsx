import { useEffect, useState } from "react";
import type { Run } from "../../../api/client";
import { overview, duration } from "./overview";
import "./overview.css";

/** Refresh the age label locally without issuing extra provider requests. */
export function RunOverview({
  run,
  active,
  interrupted,
}: {
  run: Run;
  active: boolean;
  interrupted: boolean;
}) {
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    if (!active) return;
    const clock = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(clock);
  }, [active]);
  const r = run.remote;
  if (!r) return null;
  const o = overview(
    r,
    run.status,
    run.events,
    !!run.recipe.data.split.validation,
  );
  const age =
    r.observed == null
      ? undefined
      : Math.max(0, Math.floor(now / 1000 - r.observed));
  const health = !active
    ? "Archived"
    : interrupted
      ? "Disconnected"
      : age == null
        ? "Connecting"
        : age >= 15
          ? "Stale"
          : r.events_degraded
            ? "Event refresh interrupted"
            : "Live";
  const stale = active && health !== "Live";
  return (
    <div className="run-overview">
      <header>
        <h3 role="status">
          {stale ? "Last confirmed · " : ""}
          {o.title}
        </h3>
        <span>
          {health}
          {active && age != null ? " · provider synced " + age + "s ago" : ""}
        </span>
      </header>
      <p>{o.next}</p>
      {stale && age != null && (
        <p>
          Remote job may still be running.{" "}
          {r.events_synced_at != null &&
            "Last event refresh " +
              new Date(r.events_synced_at * 1000).toLocaleTimeString()}
        </p>
      )}
      <div className="run-values">
        <span>Queue {o.queue}</span>
        <span>Runtime {duration(r.elapsed_seconds)}</span>
        {o.device && (
          <span>
            {o.device.device} · {String(o.device.precision ?? "")}
          </span>
        )}
      </div>
      {o.step != null && (
        <>
          <p>
            Optimizer step {o.step}
            {o.total && o.step <= o.total
              ? " / " +
                o.total +
                " · " +
                Math.floor((100 * o.step) / o.total) +
                "% of updates"
              : ""}
          </p>
          {!!o.total && o.step <= o.total && (
            <progress
              aria-label="Optimizer updates"
              max={o.total}
              value={o.step}
            />
          )}
          <div className="run-values">
            {o.train && (
              <span>
                Train {o.train.loss?.toFixed(4)} @ {o.train.step}
              </span>
            )}
            {o.valid && (
              <span>
                Validation {o.valid.eval_loss?.toFixed(4)} @ {o.valid.step}
              </span>
            )}
          </div>
        </>
      )}
      <ol className="phase-strip">
        {[
          ["Hardware", ""],
          ["Setup", ""],
          ["Data", "dataset_loading|dataset_split|tokenization"],
          [
            "Model",
            "tokenizer_loading|weight_loading|selection_application|trainer_initialization|gradient_preflight|optimizer_verification|weight_sampling",
          ],
          ["Training", "optimization|validation"],
          [
            "Save",
            "adapter_save|adapter_reload|adapter_merge|serialization|checkpoint_upload|checkpoint_reload|update_verification",
          ],
        ].map(([label, keys], i) => {
          const phase = o.history
            .filter((h) => keys?.split("|").includes(h.op[0]))
            .at(-1);
          const lastOperation = [
            "",
            "",
            "tokenization",
            "optimizer_verification",
            "optimization",
            "checkpoint_reload",
          ][i];
          const completed =
            i === 0
              ? r.started_at != null || r.state === "RUNNING"
              : i === 1
                ? r.environment === "ready" || !!o.device
                : o.history.some(
                    (h) => h.op[0] === lastOperation && h.result === "Done",
                  );
          const current =
            active &&
            !r.released &&
            !completed &&
            (i === 0
              ? r.state === "SCHEDULING"
              : i === 1
                ? r.environment === "started" && !o.device
                : phase &&
                  phase === o.history.at(-1) &&
                  phase.result !== "Failed");
          return (
            <li key={label} aria-current={current ? "step" : undefined}>
              {phase?.result === "Failed"
                ? "Failed · "
                : current
                  ? "◉ "
                  : completed
                    ? "✓ "
                    : "○ "}
              {label}
            </li>
          );
        })}
      </ol>
      <details>
        <summary>Execution details</summary>
        {r.environment && <p>Environment · {r.environment}</p>}
        {!o.history.length && <p>No worker phases recorded yet.</p>}
        {o.history.map((h) => (
          <div className="phase-row" key={h.id}>
            <span>{h.op[1]}</span>
            <span>
              {h.result} {h.seconds != null && duration(h.seconds)}
            </span>
          </div>
        ))}
      </details>
    </div>
  );
}
