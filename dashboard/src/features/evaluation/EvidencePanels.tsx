import { useState } from "react";
import { InfoHint } from "../../ui/InfoHint";
import { pct, pp, type Report } from "./evidenceSchema";
import "./analysis.css";
import { Observations } from "./Observations";
import { GainIntervalChart } from "./GainIntervalChart";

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

function Reliability({ r }: { r: Report }) {
  return (
    <>
      <div className="ev-reliability">
        {["Tool errors · lower is better", "Recovery · higher is better"].map(
          (title, i) => (
            <div key={title}>
              <h3>{title}</h3>
              {["base", "sft"].map((arm) => {
                const values = r.behavior[arm];
                const rate = values?.[i ? "recovery_pct" : "tool_error_pct"];
                const label = arm === "base" ? "Reference" : "Candidate";
                if (rate === undefined)
                  return (
                    <p key={arm}>
                      {label} ·{" "}
                      {i && values?.tool_errors === 0
                        ? "Undefined: no errors"
                        : "Unavailable: missing or inconsistent counts"}
                    </p>
                  );
                return (
                  <Bar
                    key={arm}
                    label={label}
                    width={rate / 100}
                    value={
                      (i ? values?.recovered : values?.tool_errors) +
                      "/" +
                      (i ? values?.tool_errors : values?.generations) +
                      " · " +
                      rate.toFixed(2) +
                      "%"
                    }
                    color={i === 0 ? "sub" : "val"}
                  />
                );
              })}
            </div>
          ),
        )}
      </div>
      <p>
        Recovery means passing every test despite a tool error. The sets of
        error cases may differ.
      </p>
    </>
  );
}

function Tasks({ r, token }: { r: Report; token: string }) {
  const [task, select] = useState<number | null>(null);
  const [sort, set] = useState<keyof Report["tasks"][number]>("gain");
  const [asc, order] = useState(true);
  const rows = [...r.tasks].sort(
    (a, b) => (a[sort] - b[sort]) * (asc ? 1 : -1),
  );
  return (
    <details>
      <summary>Individual tasks · sort by column</summary>
      {token && <Observations key={task} r={r} token={token} task={task} />}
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
                    {["Task", "Reference", "Candidate", "Gain"][i]}
                    {sort === key ? (asc ? " ↑" : " ↓") : ""}
                  </button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((t) => (
              <tr key={t.task_id}>
                <td>
                  {token ? (
                    <button
                      aria-pressed={task === t.task_id}
                      onClick={() =>
                        select(task === t.task_id ? null : t.task_id)
                      }
                    >
                      {t.task_id}
                    </button>
                  ) : (
                    t.task_id
                  )}
                </td>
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
            <th>Reference</th>
            <th>Candidate</th>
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
export function EvidencePanels({
  r,
  token = "",
  tab,
}: {
  r: Report;
  token?: string;
  tab?: string;
}) {
  const total = r.better + r.worse + r.tied;

  return (
    <>
      <section hidden={!!tab && !["Overview"].includes(tab)}>
        <h2>
          Performance <InfoHint topic="compare" />
        </h2>
        <p>
          {r.profile} · {r.source} · {total} tasks × {r.attempts} attempts per
          model · mean fraction of tests passed (including example)
        </p>
        <Bar label="Reference" width={r.base} value={pct(r.base)} color="val" />
        <Bar label="Candidate" width={r.sft} value={pct(r.sft)} />
        <p>
          Relative change{" "}
          {r.relative_pct === null
            ? "undefined at zero baseline"
            : r.relative_pct.toFixed(2) + "%"}
        </p>
      </section>
      <section hidden={!!tab && !["Overview", "Statistics"].includes(tab)}>
        <h2>
          Mean gain · {r.verdict} <InfoHint topic="interval" />
        </h2>
        <GainIntervalChart key={r.evaluation_id} r={r} />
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
      <section hidden={!!tab && !["Overview", "Tasks"].includes(tab)}>
        <h2>
          Task outcomes <InfoHint topic="direction" />
        </h2>
        <div className="ev-stack" aria-hidden="true">
          {[r.better, r.tied, r.worse].map((v, i) => (
            <span
              key={i}
              style={{
                width: pct(v / total),
                background: ["var(--mint)", "var(--sub)", "var(--error)"][i],
              }}
            />
          ))}
        </div>
        <header>
          {[r.better, r.tied, r.worse].map((v, i) => (
            <span key={i}>
              {["Improved", "Tied", "Regressed"][i]} · {v} ({pct(v / total)})
            </span>
          ))}
        </header>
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
            <Tasks token={token} r={r} />
          </>
        ) : (
          <p>
            Course summary only · Individual observations were not retained. No
            attempt export or replay.
          </p>
        )}
      </section>
      <section hidden={!!tab && !["Reliability"].includes(tab)}>
        <h2>
          Agent reliability <InfoHint topic="behavior" />
        </h2>
        {r.source === "aggregate" ? (
          <Reliability r={r} />
        ) : (
          <p>
            No agent telemetry available for this evaluation. Scores use the
            recorded test outcomes.
          </p>
        )}
        <details>
          <summary>Generation metrics</summary>
          <Behavior r={r} />
        </details>
      </section>
      <section hidden={!!tab && !["Statistics"].includes(tab)}>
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
