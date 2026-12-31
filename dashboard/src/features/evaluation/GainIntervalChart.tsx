import { InfoHint } from "../../ui/InfoHint";
import { useState } from "react";
import { pct, pp, type Report } from "./evidenceSchema";

type Mark = { value: number; count: number; label: string };
function distribution(r: Report) {
  const tasks: Mark[] = [],
    bins: Mark[] = [];
  if (r.source !== "task-level") return { tasks, bins, error: "" };
  const ids = new Set(r.tasks.map((t) => t.task_id));
  if (
    !ids.size ||
    ids.size !== r.tasks.length ||
    ids.size !== r.better + r.worse + r.tied ||
    r.tasks.filter((t) => t.gain > 0).length !== r.better ||
    r.tasks.filter((t) => t.gain < 0).length !== r.worse ||
    r.tasks.some((t) => Math.abs(t.sft - t.base - t.gain) > 1e-10)
  )
    return {
      tasks,
      bins,
      error: "Inconsistent task pairs; distribution unavailable.",
    };
  const grouped = new Map<number, Mark>();
  for (const t of r.tasks) {
    const value = t.gain * 100;
    const item = grouped.get(value) ?? { value, count: 0, label: "" };
    item.count++;
    item.label =
      item.count > 1
        ? item.count + " tasks · " + pp(value)
        : "Task " +
          t.task_id +
          " · " +
          pct(t.base) +
          " → " +
          pct(t.sft) +
          " · " +
          pp(value);
    grouped.set(value, item);
  }
  tasks.push(...grouped.values());
  const total = r.settings.bootstrap.n_resamples;
  if (!r.settings.bootstrap.enabled) return { tasks, bins, error: "" };
  if (
    !r.interval_pp ||
    !r.histogram.length ||
    r.histogram.reduce((a, b) => a + b.count, 0) !== total ||
    r.histogram.some(
      (b, i) =>
        !Number.isInteger(b.count) ||
        b.count < 0 ||
        b.low > b.high ||
        (r.histogram[i - 1]?.high ?? -Infinity) > b.low + 1e-9,
    )
  )
    return {
      tasks,
      bins,
      error: "Bootstrap counts unavailable or inconsistent.",
    };
  for (const b of r.histogram)
    bins.push({
      value: (b.low + b.high) / 2,
      count: b.count,
      label:
        pp(b.low) +
        " to " +
        pp(b.high) +
        ": " +
        b.count +
        " draws · " +
        pct(b.count / total),
    });
  return { tasks, bins, error: "" };
}

/** Include every supported observation and reference line in a padded linear domain. */
export function gainAxis(values: number[]) {
  const lo = Math.min(0, ...values),
    hi = Math.max(0, ...values);
  const span = Math.max(0.01, hi - lo);
  const unit = 10 ** Math.floor(Math.log10(span / 4));
  const step =
    unit * ([1, 2, 2.5, 5, 10].find((f) => unit * f >= span / 4) ?? 10);
  const first = Math.floor((lo - span * 0.04) / step),
    last = Math.ceil((hi + span * 0.04) / step);
  return {
    ticks: Array.from({ length: last - first + 1 }, (_, i) =>
      Number(((first + i) * step).toPrecision(6)),
    ),
    x: (n: number) => 6 + (88 * (n / step - first)) / (last - first) + "%",
  };
}

function Marks({
  marks,
  bootstrap,
  x,
}: {
  marks: Mark[];
  bootstrap: boolean;
  x: (v: number) => string;
}) {
  const peak = Math.max(1, ...marks.map((m) => m.count));
  const bars = bootstrap && peak > 10;
  return (
    <>
      {marks.map((m, i) => {
        if (!m.count) return null;
        const n = bars ? 0 : Math.min(10, m.count);
        return (
          <g key={i} tabIndex={0} aria-label={m.label} className="ev-mark">
            <title>{m.label}</title>
            {bars ? (
              <rect
                x={x(m.value)}
                width="8"
                transform="translate(-4 0)"
                y={102 - (84 * m.count) / peak}
                height={(84 * m.count) / peak}
              />
            ) : (
              Array.from({ length: n }, (_, j) => (
                <circle key={j} cx={x(m.value)} cy={98 - 8 * j} r="3" />
              ))
            )}
            {m.count > n && !bars && (
              <text x={x(m.value)} y="16" textAnchor="middle">
                {m.count}
              </text>
            )}
          </g>
        );
      })}
    </>
  );
}

/** Align the interval with either recorded task differences or binned bootstrap estimates. */
export function GainIntervalChart({ r, mode }: { r: Report; mode?: string }) {
  const { bins, tasks, error } = distribution(r);
  const [individual, setIndividual] = useState(false);
  const [guide, show] = useState(true);
  const bootstrap =
    !!bins.length && (mode ? mode === "Paired differences" : !individual);
  const marks = mode === "Model distributions" ? [] : bootstrap ? bins : tasks;
  const ci = r.interval_pp;
  const target = guide && r.practical !== null;
  const { ticks, x } = gainAxis([
    r.gain_pp,
    ...(ci ?? []),
    target ? r.threshold : 0,
    ...(mode === "Model distributions"
      ? []
      : bootstrap
        ? r.histogram.flatMap((b) => [b.low, b.high])
        : tasks.map((t) => t.value)),
  ]);
  const [focus, describe] = useState("");
  return (
    <>
      <header>
        <strong className="ev-estimate">{pp(r.gain_pp)}</strong>
        {ci && r.confidence ? (
          <span>
            {Number((100 * r.confidence).toFixed(3))}% paired bootstrap ·{" "}
            {pp(ci[0])} to {pp(ci[1])}
          </span>
        ) : (
          <span>Interval unavailable</span>
        )}
      </header>
      {!mode && !!bins.length && (
        <div className="group">
          <button aria-pressed={bootstrap} onClick={() => setIndividual(false)}>
            Bootstrap means
          </button>
          <button aria-pressed={!bootstrap} onClick={() => setIndividual(true)}>
            Individual tasks
          </button>
        </div>
      )}
      {target && (
        <div className="ev-guide">
          <span
            style={{
              left: x(r.threshold),
              transform: `translateX(-${x(r.threshold)})`,
            }}
          >
            Minimum gain · {pp(r.threshold)}
          </span>
        </div>
      )}
      <svg
        className="ev-chart"
        width="100%"
        height="215"
        aria-label="Candidate minus reference in percentage points"
        onFocus={(e) => describe(e.target.getAttribute("aria-label") ?? "")}
        onBlur={() => describe("")}
      >
        {ticks.map((t) => (
          <g key={t}>
            <line
              x1={x(t)}
              x2={x(t)}
              y1="8"
              y2="181"
              stroke={t ? "var(--edge)" : "var(--text)"}
              strokeDasharray={t ? "" : "5 4"}
            />
            <text x={x(t)} y="200" textAnchor="middle">
              {t}
            </text>
          </g>
        ))}
        <line x1="6%" x2="94%" y1="181" y2="181" stroke="var(--sub)" />
        {target && r.threshold !== 0 && (
          <line
            x1={x(r.threshold)}
            x2={x(r.threshold)}
            y1="0"
            y2="181"
            stroke="var(--val)"
            strokeWidth="2"
            strokeDasharray="2 4"
          />
        )}
        {target && (
          <circle cx={x(r.threshold)} cy="3" r="3" fill="var(--val)" />
        )}
        {!marks.length && (
          <text x={x(0)} y="42" textAnchor="middle">
            Zero
          </text>
        )}
        <Marks marks={marks} x={x} bootstrap={bootstrap} />
        {ci && (
          <g stroke="var(--mint)" strokeWidth="3">
            <line x1={x(ci[0])} x2={x(ci[1])} y1="140" y2="140" />
            {ci.map((v, i) => (
              <line key={i} x1={x(v)} x2={x(v)} y1="130" y2="150" />
            ))}
          </g>
        )}
        <circle
          cx={x(r.gain_pp)}
          cy="140"
          r="8"
          fill="var(--mint)"
          stroke="var(--panel)"
          strokeWidth="2"
        />
        {ci &&
          parseFloat(x(ci[1])) - parseFloat(x(ci[0])) > 22 &&
          ci.map((n, i) => (
            <text
              key={i}
              className="ev-bound"
              x={x(n)}
              y="166"
              textAnchor="middle"
            >
              {pp(n)}
            </text>
          ))}
        <text x={x(r.gain_pp)} y="123" textAnchor="middle">
          {pp(r.gain_pp)}
        </text>
      </svg>
      <header>
        <span>
          ← Reference better · 0 = no change · Candidate better → (pp)
        </span>
        {r.practical !== null && (
          <div className="ev-target">
            <label>
              <input
                type="checkbox"
                checked={guide}
                onChange={(e) => show(e.target.checked)}
              />{" "}
              Show minimum gain · {pp(r.threshold)}
            </label>
            <InfoHint topic="threshold" />
          </div>
        )}
      </header>
      {focus && <p>{focus}</p>}
      {error && <p>{error}</p>}
      {bootstrap ? (
        <details>
          <summary>
            Bootstrap means ·{" "}
            {bins.every((b) => b.count <= 10)
              ? "one dot per draw in bin"
              : "bar height = count"}{" "}
            · bin counts · {r.settings.bootstrap.n_resamples} draws
          </summary>
          {bins.map((b, i) => (
            <p key={i}>{b.label}</p>
          ))}
        </details>
      ) : (
        !!marks.length && (
          <p>
            One dot per task; tall stacks labeled with total count. Whiskers
            describe uncertainty in the mean, not task spread.
          </p>
        )
      )}
      <p>{r.interpretation}</p>
      {ci && (
        <p>
          {r.source === "aggregate" ? "Reported" : "Recomputed"} ·{" "}
          {r.interval_source}
        </p>
      )}
    </>
  );
}
