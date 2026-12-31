import type { jobs } from "../../../api/client";
import type { z } from "zod";
/** Open existing results without starting a new inference request. */
export function EvaluationHistory({
  rows,
  open,
}: {
  rows: z.infer<typeof jobs>;
  open: (key: string) => void;
}) {
  const evaluations = rows.filter(
    (row) =>
      row.analysis_summary ||
      ["evaluation", "evaluate", "fresh"].includes(row.action),
  );
  return (
    <section>
      <header>
        <h2>Evaluations · {evaluations.length}</h2>
        <button
          onClick={() =>
            document.querySelector<HTMLElement>("main h1")?.focus()
          }
        >
          ↑ New comparison
        </button>
      </header>
      {!evaluations.length && <p>No evaluation runs yet.</p>}
      {evaluations.map((r) => (
        <section key={r.id}>
          <header>
            <b>
              {r.comparison?.protocol ?? r.profile} · {r.status}
            </b>
            <small>
              {r.created.slice(0, 10)} · {r.id.slice(0, 8)}
            </small>
          </header>
          <p>
            {r.comparison
              ? r.comparison.reference + " → " + r.comparison.candidate
              : r.label}
          </p>
          <header>
            {r.analysis_summary ? (
              <strong>
                Gain {r.analysis_summary.gain > 0 ? "+" : ""}
                {r.analysis_summary.gain.toFixed(2)} pp ·{" "}
                {r.analysis_summary.source}
              </strong>
            ) : (
              <small>{r.stage}</small>
            )}
            <button onClick={() => open(r.id)}>
              {r.analysis_summary
                ? "View results"
                : r.status === "failed" && r.comparison
                  ? "Open run & check recovery"
                  : "Open run"}{" "}
              →
            </button>
          </header>
        </section>
      ))}
    </section>
  );
}
