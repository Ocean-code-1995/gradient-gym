import { useState } from "react";
import { InfoHint } from "../../ui/InfoHint";
import { pct, pp, type Report } from "./evidenceSchema";
import "./analysis.css";

function Bar({
  label,
  value,
  width,
  color = "mint",
}: {
  label: string;
  value: string;
  width: number;
  color?: string;
}) {
  return (
    <div className="ev-bar">
      <span>{label}</span>
      <div>
        <div
          style={{ width: pct(width), background: "var(--" + color + ")" }}
        />
      </div>
      <span>{value}</span>
    </div>
  );
}

function Interval({ r }: { r: Report }) {
  if (!r.interval_pp || !r.confidence) return <p>Interval unavailable</p>;
  const [lo, hi] = r.interval_pp;
  const extent = Math.max(1, Math.abs(lo), Math.abs(hi), Math.abs(r.gain_pp));
  const x = (v: number) => 50 + (47 * v) / extent;
  return (
    <>
      <p>
        {Number((100 * r.confidence).toFixed(3))}% paired bootstrap · {pp(lo)}{" "}
        to {pp(hi)} · {r.interval_source}
      </p>
      <div className="ev-range" aria-hidden="true">
        <i style={{ left: x(lo) + "%", width: x(hi) - x(lo) + "%" }} />
        <b style={{ left: x(r.gain_pp) + "%" }} />
      </div>
      <header>
        <span>{pp(-extent)}</span>
        <span>0 · no change</span>
        <span>{pp(extent)}</span>
      </header>
      {r.practical !== null && (
        <p>
          Lower bound {r.practical ? "exceeds" : "does not exceed"} the
          exploratory {r.threshold} pp threshold.
        </p>
      )}
    </>
  );
}

function GainDistribution({ r }: { r: Report }) {
  const bins = Array<number>(10).fill(0);
  for (const task of r.tasks) {
    const i = Math.min(9, Math.floor((task.gain + 1) * 5));
    bins[i] = (bins[i] ?? 0) + 1;
  }
  return (
    <details>
      <summary>Task gain distribution · 20 pp bins</summary>
      <p>
        Lower bounds included; final bin includes +100 pp. Ties fall in 0 to 20
        pp.
      </p>
      {bins.map((count, i) => (
        <Bar
          key={i}
          label={String(i * 20 - 100) + " to " + String(i * 20 - 80)}
          value={String(count)}
          width={count / r.tasks.length}
          color={i < 5 ? "val" : "mint"}
        />
      ))}
    </details>
  );
}

function Tasks({ r }: { r: Report }) {
  const [sort, set] = useState<keyof Report["tasks"][number]>("gain");
  const [asc, order] = useState(true);
  const rows = [...r.tasks].sort(
    (a, b) => (a[sort] - b[sort]) * (asc ? 1 : -1),
  );
  return (
    <details>
      <summary>Individual tasks · sort by column</summary>
      <div className="scroll ev-tasks" tabIndex={0}>
        <table aria-label="Paired task scores">
          <thead>
            <tr>
              {(["task_id", "base", "sft", "gain"] as const).map((key, i) => (
                <th
                  key={key}
                  aria-sort={
                    sort === key ? (asc ? "ascending" : "descending") : "none"
                  }
                >
                  <button
                    onClick={() => {
                      order(sort !== key || !asc);
                      set(key);
                    }}
                  >
                    {["Task", "Base", "SFT", "Gain"][i]}
                    {sort === key ? (asc ? " ↑" : " ↓") : ""}
                  </button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((t) => (
              <tr key={t.task_id}>
                <td>{t.task_id}</td>
                <td>{pct(t.base)}</td>
                <td>{pct(t.sft)}</td>
                <td>
                  {pp(t.gain * 100)}
                  <meter
                    aria-label="Task gain"
                    min={-1}
                    max={1}
                    value={t.gain}
                  />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}

const metrics = {
  turns: "Model turns",
  turns_per_generation: "Turns / generation",
  tokens_per_turn: "Tokens / turn",
  tool_errors: "Generations with tool errors",
  tool_error_pct: "Tool error rate (%)",
  truncations: "Truncations",
  minutes: "Minutes",
};

function Behavior({ r }: { r: Report }) {
  const keys = Object.entries(metrics).filter(([k]) =>
    ["base", "sft"].some((a) => r.behavior[a]?.[k] !== undefined),
  );
  return keys.length ? (
    <div className="scroll" tabIndex={0}>
      <table>
        <thead>
          <tr>
            <th>Descriptive metric</th>
            <th>Base</th>
            <th>SFT</th>
          </tr>
        </thead>
        <tbody>
          {keys.map(([k, label]) => (
            <tr key={k}>
              <td>{label}</td>
              {["base", "sft"].map((a) => (
                <td key={a}>
                  {r.behavior[a]?.[k]?.toLocaleString(undefined, {
                    maximumFractionDigits: 2,
                  }) ?? "—"}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  ) : (
    <p>No agent telemetry recorded.</p>
  );
}

function test(value: number, alpha: number) {
  return (
    "p = " + value.toPrecision(4) + (value < alpha ? " < " : " ≥ ") + alpha
  );
}

/** Separate uncertainty in mean gain from direction and subset sensitivity. */
export function EvidencePanels({ r }: { r: Report }) {
  const total = r.better + r.worse + r.tied;
  const peak = Math.max(1, ...r.histogram.map((b) => b.count));
  return (
    <>
      <section>
        <h2>
          Performance <InfoHint topic="compare" />
        </h2>
        <p>
          {r.profile} · {r.source} · {total} tasks × {r.attempts} attempts per
          model · mean fraction of tests passed (including example)
        </p>
        <Bar label="Base" width={r.base} value={pct(r.base)} color="val" />
        <Bar label="Full SFT" width={r.sft} value={pct(r.sft)} />
        <p>
          <b>{pp(r.gain_pp)}</b> · relative change{" "}
          {r.relative_pct === null
            ? "undefined at zero baseline"
            : r.relative_pct.toFixed(2) + "%"}
        </p>
      </section>
      <section>
        <h2>
          Mean gain · {r.verdict} <InfoHint topic="interval" />
        </h2>
        <Interval r={r} />
        {r.permutation_p !== null && (
          <p>
            Two-sided paired permutation · {test(r.permutation_p, r.alpha)} ·
            assumes exchangeable labels.
          </p>
        )}
        <p>
          Exploratory · conditional on these checkpoints, not variation across
          training seeds.
        </p>
      </section>
      <section>
        <h2>
          Task outcomes <InfoHint topic="direction" />
        </h2>
        <Bar
          label="Improved"
          width={r.better / total}
          value={String(r.better)}
        />
        <Bar
          label="Tied"
          width={r.tied / total}
          value={String(r.tied)}
          color="sub"
        />
        <Bar
          label="Regressed"
          width={r.worse / total}
          value={String(r.worse)}
          color="error"
        />
        <p>
          Win rate excluding ties: {r.win_rate === null ? "—" : pct(r.win_rate)}{" "}
          · win/loss ratio {r.ratio?.toFixed(2) ?? "—"}
        </p>
        {r.sign_p !== null && (
          <p>
            Exact two-sided sign test · {test(r.sign_p, r.alpha)} · direction
            only, not magnitude. Ties excluded.
          </p>
        )}
        {r.tasks.length ? (
          <>
            <GainDistribution r={r} />
            <Tasks r={r} />
          </>
        ) : (
          <p>Individual task scores unavailable in this aggregate report.</p>
        )}
      </section>
      <section>
        <h2>
          Agent behavior <InfoHint topic="behavior" />
        </h2>
        <Behavior r={r} />
      </section>
      <section>
        <h2>
          Robustness <InfoHint topic="stability" />
        </h2>
        {!r.tasks.length ? (
          <p>
            Course interval fixed. Bootstrap draws, subset analysis and
            permutation require individual task pairs.
          </p>
        ) : (
          <>
            {r.histogram.length > 0 && (
              <>
                <p>Bootstrap distribution of mean gain · counts by bin</p>
                <div className="ev-hist">
                  {r.histogram.map((b, i) => (
                    <div
                      key={i}
                      title={pp(b.low) + " to " + pp(b.high) + ": " + b.count}
                      style={{ height: pct(b.count / peak) }}
                    />
                  ))}
                </div>
                <header>
                  <span>{pp(r.histogram[0]!.low)}</span>
                  <span>{pp(r.histogram.at(-1)!.high)}</span>
                </header>
                <details>
                  <summary>Bin counts</summary>
                  {r.histogram.map((b, i) => (
                    <p key={i}>
                      {pp(b.low)} to {pp(b.high)}: {b.count}
                    </p>
                  ))}
                </details>
              </>
            )}
            {r.subsets.length ? (
              <>
                <p>
                  Distinct tasks without replacement · central 95% of subset
                  draws, not confidence intervals
                </p>
                {r.subsets.map((s) => (
                  <p key={s.size}>
                    {s.size} tasks · median {pp(s.median_pp)} ·{" "}
                    {pp(s.range_pp[0])} to {pp(s.range_pp[1])} ·{" "}
                    {pct(s.positive)} positive
                  </p>
                ))}
              </>
            ) : (
              <p>
                No subset draws available with these settings and task count.
              </p>
            )}
          </>
        )}
      </section>
    </>
  );
}
