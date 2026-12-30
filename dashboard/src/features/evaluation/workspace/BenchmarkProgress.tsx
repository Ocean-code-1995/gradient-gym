import type { Run } from "../../../api/client";
/** Report measured counts only, including the transition from Jobs to Docker. */
export function BenchmarkProgress({ run }: { run: Run }) {
  const d = run.design;
  if (!d) return null;
  const phases = [
    ["base", "Reference"],
    ["sft", "Candidate"],
    ["scoring", "Isolated scoring"],
  ] as const;
  const latest = run.events.at(-1);
  const state =
    run.status !== "running"
      ? run.status
      : latest?.stage === "analysis"
        ? "Computing paired statistics"
        : latest?.stage === "scoring"
          ? "Scoring locally in Docker"
          : run.remote?.released
            ? "Retrieving answers · scoring pending"
            : run.remote?.reason === "hardware_pending"
              ? "Waiting for requested hardware"
              : latest?.stage === "base" || latest?.stage === "sft"
                ? latest.step === 0
                  ? "Loading model"
                  : "Generating answers"
                : "Waiting for generation";
  return (
    <section>
      <header>
        <h2>MBPP · single-turn</h2>
        <b role="status">{state}</b>
      </header>
      {phases.map(([stage, label]) => {
        const event = run.events.filter((e) => e.stage === stage).at(-1);
        return (
          <div key={stage}>
            <p>
              {label}{" "}
              {stage !== "scoring" &&
                "· " +
                  (stage === "base" ? d.reference.label : d.candidate.label)}
            </p>
            {stage === "base" && d.reuse ? (
              <b>Reused verified reference</b>
            ) : event?.step != null && event.total ? (
              <>
                <progress
                  style={{ width: "100%", accentColor: "var(--mint)" }}
                  aria-label={label}
                  max={event.total}
                  value={event.step}
                />
                {event.step} / {event.total}
              </>
            ) : (
              <small>No measurements yet</small>
            )}
          </div>
        );
      })}
      <details>
        <summary>Execution log · progress only</summary>
        {run.events
          .filter((e) => phases.some(([stage]) => stage === e.stage))
          .slice(-80)
          .map((e) => (
            <p key={e.id}>
              {e.time?.slice(11, 19)} UTC · {e.stage} · {e.step} / {e.total}
            </p>
          ))}
      </details>
    </section>
  );
}
