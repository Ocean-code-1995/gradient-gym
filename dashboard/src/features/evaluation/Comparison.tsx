import { endpoint, type Run } from "../../api/client";
import { InfoHint } from "../../ui/InfoHint";
const pct = (v: number) => (v * 100).toFixed(2) + "%";
/** Display paired scores as percentages and the gain and interval in percentage points. */
export function Comparison({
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
          ["Reference", pct(r.base)],
          ["Candidate", pct(r.sft)],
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
              <th>Reference</th>
              <th>Candidate</th>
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
