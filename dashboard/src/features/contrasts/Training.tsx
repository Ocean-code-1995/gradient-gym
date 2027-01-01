import { GradientTrend } from "../optimization/GradientTrend";
import { compatible, display, type ViewProps, type Data } from "./comparison";
import { Plot, type Trace } from "./Plot";
import { Switch } from "./ComparisonTabs";
import { gainAxis } from "../evaluation/GainIntervalChart";
import { pp, pct } from "../evaluation/evidenceSchema";

export function traces(data: Data, labels: string[], window = 1) {
  return data.arms.flatMap((arm, i) =>
    (["loss", "eval_loss"] as const).map((k) => {
      const pts = arm.series.flatMap((t) => {
        const y = t[k];
        return y == null ? [] : [{ x: t.step, y }];
      });
      const validation = k === "eval_loss";
      const points: Trace["points"] = pts.map(({ x, y }, j) => {
        const group = pts.slice(Math.max(0, j + 1 - window), j + 1);
        return [
          x,
          validation
            ? y
            : group.reduce((sum, p) => sum + p.y, 0) / group.length,
        ];
      });
      return {
        role: i,
        validation,
        name:
          (i ? "C" : "R") +
          " · " +
          labels[i] +
          (validation ? " · validation" : " · training"),
        points,
      };
    }),
  );
}
function Metrics({ data }: { data: Data }) {
  const linked = compatible(data);
  const vals = data.arms.map((a) =>
    a.series.filter((t) => t.eval_loss != null),
  );
  return (
    <div className="cmp-scroll">
      <table>
        <thead>
          <tr>
            <th>Training</th>
            <th>● Reference</th>
            <th>◆ Candidate</th>
            <th>Δ C − R</th>
          </tr>
        </thead>
        <tbody>
          {Object.entries({
            "Mean train loss ↓": "mean",
            "Final validation ↓": "final",
            "Trainable parameters": "parameters",
            "Trainable share (%)": "share",
            "Training (s)": "seconds",
            "Allocator peak (GiB)": "peak",
            "Estimated training job ($)": "estimate",
            "Samples / s": "throughput",
            "Adapter export (s)": "export_seconds",
          }).map(([title, k]) => {
            const [a, b] = data.arms.map(({ metrics: m }, i) =>
              k === "final"
                ? vals[i]?.at(-1)?.eval_loss
                : k === "share"
                  ? m.total && m.parameters != null
                    ? (100 * m.parameters) / m.total
                    : null
                  : m[k],
            );
            const digits = ["mean", "final"].includes(k)
              ? 4
              : k === "parameters"
                ? 0
                : 2;
            return (
              <tr key={k}>
                <td>{title}</td>
                <td>{display(a, digits)}</td>
                <td>{display(b, digits)}</td>
                <td>
                  {a != null && b != null && (digits !== 4 || linked)
                    ? display(b - a, digits)
                    : "—"}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
export function Overview({
  data,
  labels,
  go,
}: ViewProps & { go: (v: string) => void }) {
  const r = data.report;
  const axis = r?.interval_pp
    ? gainAxis([...r.interval_pp, r.gain_pp])
    : undefined;
  return (
    <>
      <section>
        <header>
          <h2>Comparison at a glance</h2>
          {r && <strong>{r.verdict}</strong>}
        </header>
        {r && (
          <div className="metrics">
            <div>
              Mean test score
              <strong>
                {pct(r.base)} → {pct(r.sft)}
              </strong>
            </div>
            <div>
              Candidate gain<strong>{pp(r.gain_pp)}</strong>
            </div>
            <div>
              Paired interval
              <strong>{r.interval_pp?.map(pp).join(" to ") ?? "—"}</strong>
            </div>
          </div>
        )}
        {data.matrix && (
          <p>
            Tasks solved at least once · R {data.matrix[0] + data.matrix[1]} → C{" "}
            {data.matrix[0] + data.matrix[2]} of {r?.tasks.length}
          </p>
        )}
        <Metrics data={data} />
        <p>Estimates are not invoices. Deltas use unrounded values.</p>
      </section>
      <div className="cmp-cols">
        <section>
          <button onClick={() => go("Training")}>Validation trend →</button>
          {compatible(data) ? (
            <Plot
              mini
              traces={traces(data, labels).filter((t) => t.validation)}
              x="Step"
              y="Loss"
            />
          ) : (
            <p>Separate histories · comparability unverified</p>
          )}
        </section>
        {r && (
          <section>
            <button onClick={() => go("Performance")}>Performance →</button>
            {[r.base, r.sft].map((n, i) => (
              <p key={i}>
                {i ? "C" : "R"} · {pct(n)}
                <i
                  className={i ? "cand" : "ref"}
                  style={{ width: 100 * n + "%" }}
                />
              </p>
            ))}
            <button onClick={() => go("Statistics")}>Paired gain →</button>{" "}
            {axis && r.interval_pp && (
              <svg
                width="100%"
                height="42"
                aria-label={
                  "Paired interval " + r.interval_pp.map(pp).join(" to ")
                }
              >
                <line
                  x1={axis.x(0)}
                  x2={axis.x(0)}
                  y2={38}
                  stroke="currentColor"
                />
                <line
                  x1={axis.x(r.interval_pp[0])}
                  x2={axis.x(r.interval_pp[1])}
                  y1={18}
                  y2={18}
                  stroke="var(--mint)"
                  strokeWidth={3}
                />
                <circle
                  cx={axis.x(r.gain_pp)}
                  cy={18}
                  r={6}
                  fill="var(--mint)"
                />
              </svg>
            )}
            {r.interpretation}
          </section>
        )}
      </div>
    </>
  );
}
export function Training({ data, labels, options: o, set }: ViewProps) {
  const linked = compatible(data),
    separate = o.layout === "Separate",
    mode = o.mode ?? "Both";
  const all = traces(data, labels, o.smooth ? 5 : 1);
  const visible = all.filter(
    (t, i) =>
      !o["hide" + i] &&
      (mode === "Both" || t.validation === (mode === "Validation")),
  );
  const groups = !linked
    ? [0, 1].map((i) => visible.filter((t) => t.role === i))
    : separate && mode === "Both"
      ? [false, true].map((v) => visible.filter((t) => t.validation === v))
      : [visible];
  return (
    <section>
      <header>
        <button
          aria-expanded={!!o.gradients}
          onClick={() => set("gradients", o.gradients ? "" : "yes")}
        >
          Gradients
        </button>
        <h2>Loss by optimizer update</h2>
        {linked && (
          <Switch
            label="Chart layout"
            items={["Combined", "Separate"]}
            value={o.layout ?? "Combined"}
            change={(x) => set("layout", x)}
          />
        )}
        <Switch
          label="Loss series"
          items={["Both", "Training", "Validation"]}
          value={mode}
          change={(x) => set("mode", x)}
        />
      </header>
      {o.gradients && (
        <GradientTrend
          arms={data.arms.map((a, i) => ({
            label: (i ? "C · " : "R · ") + labels[i],
            events: a.series,
            id: a.run_id,
            base: a.config.model,
            training: a.config.training,
          }))}
          spectrum={data.spectrum}
          loss={linked}
        />
      )}
      {!linked && (
        <p>
          Different or unverified objective, data or split. No shared loss scale
          or delta.
        </p>
      )}
      {all.map(
        (t, i) =>
          t.points.length > 0 && (
            <button
              key={i}
              className={t.role ? "cand" : "ref"}
              aria-pressed={!o["hide" + i]}
              onClick={() => set("hide" + i, o["hide" + i] ? "" : "yes")}
            >
              {t.validation ? "┄◆ " : "━━ "}
              {t.name}
            </button>
          ),
      )}
      <div>
        <button
          aria-pressed={!!o.smooth}
          onClick={() => set("smooth", o.smooth ? "" : "yes")}
        >
          Training moving average · 5 observations
        </button>
        <button onClick={() => set("zoom", String(Date.now()))}>
          Reset zoom
        </button>
      </div>
      <div className="cmp-cols">
        {groups.map((g, i) => (
          <div key={i}>
            <h3>
              {!linked
                ? labels[i]
                : groups.length === 1
                  ? "Loss"
                  : i
                    ? "Validation"
                    : "Training"}
            </h3>
            <Plot
              key={o.zoom}
              traces={g}
              x="Optimizer step"
              y={o.smooth ? "Loss · smoothed training" : "Loss"}
              group="loss"
            />
          </div>
        ))}
      </div>
      {data.arms.map((a, i) => {
        const vals = a.series.filter((t) => t.eval_loss != null),
          best = vals
            .slice()
            .sort((a, b) => (a.eval_loss ?? 0) - (b.eval_loss ?? 0))[0];
        return (
          <p key={i}>
            {i ? "C" : "R"} · {vals.length} validation measurements · best{" "}
            {display(best?.eval_loss, 4)} at {best?.step ?? "—"} · final at{" "}
            {vals.at(-1)?.step ?? "—"}
          </p>
        );
      })}
      <Metrics data={data} />
    </section>
  );
}
