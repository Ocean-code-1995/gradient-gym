import { Controls } from "../evaluation/Analysis";
import { GainIntervalChart } from "../evaluation/GainIntervalChart";
import { pct, pp, type Report } from "../evaluation/evidenceSchema";
import { Switch } from "./ComparisonTabs";
import { colors, type ViewProps } from "./comparison";
function Distributions({ r }: { r: Report }) {
  const arms = r.arms ?? [],
    bins = arms[0]?.bins ?? [];
  if (!bins.length || arms.length !== 2)
    return <p>Enable paired bootstrapping to see model distributions.</p>;
  const lo = bins[0]?.low ?? 0,
    hi = bins.at(-1)?.high ?? 1;
  const x = (v: number) => (hi === lo ? 50 : (100 * (v - lo)) / (hi - lo));
  const max = Math.max(...arms.flatMap((a) => a.bins.map((b) => b.count)), 1);
  return (
    <>
      <p>
        Task means · same draws and bins · {pct(r.confidence ?? 0)} intervals.
        Overlap is not a significance test.
      </p>
      <svg
        className="cmp-illustration"
        width="100%"
        height={190}
        aria-label="Bootstrap means with individual intervals"
      >
        {arms.map((arm, i) => (
          <g key={i} fill={colors[i]} stroke={colors[i]}>
            {arm.bins.map((b, j) => (
              <rect
                key={j}
                fillOpacity=".42"
                x={(100 * j) / bins.length + "%"}
                y={122 - (118 * b.count) / max}
                height={(118 * b.count) / max}
                width={100 / bins.length + "%"}
              >
                <title>
                  {i ? "C" : "R"} · {pct(b.low)}–{pct(b.high)} · {b.count}
                </title>
              </rect>
            ))}
            <line
              y1={140 + 22 * i}
              y2={140 + 22 * i}
              x1={x(arm.interval[0]) + "%"}
              x2={x(arm.interval[1]) + "%"}
              strokeWidth="3"
            />
            <circle r="5" cy={140 + 22 * i} cx={x(i ? r.sft : r.base) + "%"} />
          </g>
        ))}
        <text y="187">{pct(lo)}</text>
        <text y="187" x="100%" textAnchor="end">
          {pct(hi)}
        </text>
      </svg>
      {arms.map((a, i) => (
        <p key={i} className={i ? "cand" : "ref"}>
          {i ? "C" : "R"} · {pct(i ? r.sft : r.base)} [
          {a.interval.map(pct).join(", ")}]
        </p>
      ))}
      <details>
        <summary>Bin counts</summary>
        {bins.map((b, j) => (
          <p key={j}>
            {pct(b.low)}–{pct(b.high)} · R {b.count} · C{" "}
            {arms[1]?.bins[j]?.count}
          </p>
        ))}
      </details>
    </>
  );
}
function Stability({ r }: { r: Report }) {
  const span = Math.max(
    0.01,
    ...r.subsets.flatMap((s) => s.range_pp.map(Math.abs)),
  );
  return (
    <details>
      <summary>Subset sensitivity · not confidence intervals</summary>
      <p>
        Central 95% of draws without replacement · median marker · share above
        zero.
      </p>
      {r.subsets.map((s) => (
        <div key={s.size}>
          {s.size} tasks · {s.range_pp.map(pp).join(" to ")} · median{" "}
          {pp(s.median_pp)} · {pct(s.positive)} positive
          <svg width="100%" height={26}>
            <line x1="50%" x2="50%" y2="25" stroke="currentColor" />
            <line
              x1={50 + (48 * s.range_pp[0]) / span + "%"}
              x2={50 + (48 * s.range_pp[1]) / span + "%"}
              y1="12"
              y2="12"
              stroke="var(--mint)"
              strokeWidth="3"
            />
            <circle
              cx={50 + (48 * s.median_pp) / span + "%"}
              cy="12"
              r="6"
              fill="var(--mint)"
            />
          </svg>
        </div>
      ))}
    </details>
  );
}
type Props = ViewProps & {
  r: Report;
  busy: boolean;
  error: boolean;
  submit: (cfg: Report["settings"], save: boolean) => void;
};
export function Statistics({
  data,
  r,
  busy,
  submit,
  error,
  options: o,
  set,
}: Props) {
  const mode = o.distribution ?? "Paired differences";
  return (
    <section>
      <header>
        <h2>Candidate − reference · {r.verdict}</h2>
        <a
          download={r.evaluation_id + "-comparison.md"}
          href={
            "data:text/markdown;charset=utf-8," + encodeURIComponent(r.markdown)
          }
        >
          Export Markdown
        </a>
      </header>
      <p>
        {r.profile} · {r.better} improved / {r.tied} tied / {r.worse} regressed
        · {r.attempts} attempts per task · relative change{" "}
        {r.relative_pct?.toFixed(2) ?? "—"}%
      </p>
      {r.tasks.length > 0 && (
        <Switch
          label="Distribution"
          items={["Paired differences", "Task scores", "Model distributions"]}
          value={mode}
          change={(v) => set("distribution", v)}
        />
      )}
      <GainIntervalChart r={r} mode={mode} />
      {mode === "Model distributions" && <Distributions r={r} />}
      <h3>Two-sided tests · α {r.alpha}</h3>
      <div className="metrics">
        {Object.entries({
          "Paired permutation": r.permutation_p,
          "Exact sign · non-ties": r.sign_p,
          "Exact McNemar · solved": data.mcnemar,
        }).map(([key, p]) => (
          <div key={key}>
            {key}
            <strong>{p == null ? "—" : "p = " + p.toPrecision(4)}</strong>
          </div>
        ))}
      </div>
      <details>
        <summary>Methodology and limitations</summary>
        <p>
          Mean fraction of tests passed, averaged within task first. Permutation
          tests exchangeable labels. Sign tests equal chances of improvement and
          regression. McNemar tests equal chances of solving only on one side.
          No discordant pairs means no directional test. Secondary tests and the
          minimum gain are exploratory. A confidence interval including zero
          does not prove equivalence. One run per strategy cannot measure
          training-seed variation.
        </p>
        <p>
          Observed gain exceeds minimum:{" "}
          {r.gain_pp > r.threshold ? "yes" : "no"} · lower bound exceeds
          minimum: {r.practical == null ? "—" : r.practical ? "yes" : "no"}
        </p>
      </details>
      {!!r.subsets.length && <Stability r={r} />}
      <details>
        <summary>Statistical settings &amp; save</summary>
        <Controls
          key={JSON.stringify(r.settings)}
          r={r}
          busy={busy}
          submit={submit}
        />
      </details>
      {error && (
        <p role="alert">Analysis failed. Previous results are unchanged.</p>
      )}
      {r.path && <p>Saved · {r.path}</p>}
    </section>
  );
}
