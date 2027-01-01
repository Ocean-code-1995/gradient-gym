import type { Overlay } from "./SpectrumActivity";
import { z } from "zod";
const recording = z.object({
  diagnostics: z.object({
    mode: z.string(),
    updates: z.boolean().optional(),
    measurements: z.array(z.string()),
    interval: z.number().optional(),
  }),
});
function policy(value: unknown) {
  const parsed = recording.safeParse(value);
  if (!parsed.success) return "Recording policy not explicit";
  const d = parsed.data.diagnostics;
  const updates =
    d.mode === "research" && d.updates
      ? ["update_rms", "relative_change"]
      : d.measurements.filter((m) =>
          ["update_rms", "relative_change"].includes(m),
        );
  return (
    d.mode +
    " · " +
    (updates.length
      ? "sampled every " +
        (d.interval ?? 10) +
        " updates: " +
        updates.join(", ")
      : "parameter updates disabled")
  );
}
import { ModuleHeatmap, type Arm } from "./ModuleHeatmap";
import { useState } from "react";
import { Plot, type Trace } from "../contrasts/Plot";
type Reading = {
  step?: number | undefined;
  loss?: number | undefined;
  grad_norm?: number | undefined;
  learning_rate?: number | undefined;
  clip_limit?: number | undefined;
  above_limit?: number | undefined;
};
export function summarize(events: Reading[]) {
  const rows = new Map<number, Reading>();
  for (const e of events)
    if (e.step != null) rows.set(e.step, { ...rows.get(e.step), ...e });
  const series = Array.from(rows.values()).sort((a, b) => a.step! - b.step!);
  const sorted = series
    .filter((e) => e.grad_norm != null)
    .sort((a, b) => a.grad_norm! - b.grad_norm!);
  const n = sorted.length,
    peak = sorted.at(-1),
    final = series.filter((e) => e.grad_norm != null).at(-1);
  const clips = series.filter((e) => e.above_limit != null);
  return {
    series,
    n,
    median: n
      ? (sorted[Math.floor((n - 1) / 2)]!.grad_norm! +
          sorted[Math.floor(n / 2)]!.grad_norm!) /
        2
      : null,
    peak,
    final,
    clipping: clips.length
      ? clips.filter((e) => e.above_limit === 1).length +
        "/" +
        clips.length +
        " above limit"
      : series.some((e) => e.clip_limit != null && e.clip_limit <= 0)
        ? "Disabled"
        : "Unknown",
  };
}
export function GradientTrend({
  arms,
  spectrum,
  loss = true,
}: {
  arms: (Arm & { events: Reading[] })[];
  spectrum?: Overlay | undefined;
  loss?: boolean;
}) {
  const [log, setLog] = useState(false),
    [show, setShow] = useState(false),
    [hidden, setHidden] = useState<number[]>([]);
  const summaries = arms.map((a) => summarize(a.events));
  function plot(key: keyof Reading, title: string) {
    const traces: Trace[] = summaries.flatMap(({ series }, role) =>
      hidden.includes(role)
        ? []
        : [
            {
              name: arms[role]!.label + " · " + title,
              role,
              validation: key === "clip_limit",
              points: series.flatMap((e) =>
                e[key] == null
                  ? []
                  : [
                      [
                        e.step!,
                        log && key === "grad_norm" && e[key] === 0
                          ? null
                          : e[key],
                      ] as [number, number | null],
                    ],
              ),
            },
          ],
    );
    return traces.some((t) => t.points.length) ? (
      <Plot
        log={log && key === "grad_norm"}
        traces={traces}
        group="gradients"
        x="Optimizer step"
        y={title}
      />
    ) : null;
  }
  return (
    <section>
      <h3>Optimization · recorded updates</h3>
      <p>
        Norm depends on trainable size. Exceeding a limit does not prove
        clipping.
      </p>
      {summaries.map(({ n, median, peak, final, clipping }, i) => (
        <p key={i}>
          <button
            className={i ? "cand" : "ref"}
            aria-pressed={!hidden.includes(i)}
            onClick={() =>
              setHidden(
                hidden.includes(i)
                  ? hidden.filter((h) => h !== i)
                  : [...hidden, i],
              )
            }
          >
            {i ? "▲" : "●"} {arms[i]!.label}
          </button>{" "}
          {n} norms · Median {median?.toFixed(3) ?? "—"} · Peak{" "}
          {peak?.grad_norm?.toFixed(3) ?? "—"} at {peak?.step ?? "—"} · Final{" "}
          {final?.grad_norm?.toFixed(3) ?? "—"} · Clipping: {clipping}
        </p>
      ))}
      <label>
        <input type="checkbox" checked={log} onChange={() => setLog(!log)} />
        Log norm (omits zeros)
      </label>
      {loss && (
        <label>
          <input
            type="checkbox"
            checked={show}
            onChange={() => setShow(!show)}
          />
          Show training loss
        </label>
      )}
      {plot("grad_norm", "Global L2 norm")}
      {plot("clip_limit", "Clip limit")}
      {plot("learning_rate", "Learning rate")}
      {show && loss && plot("loss", "Loss")}
      {arms.map((a) => (
        <p key={a.label}>
          {a.label} · {policy(a.training)}
        </p>
      ))}
      {arms.length > 1 && (
        <p>Recording overhead can affect runtime comparisons.</p>
      )}
      <ModuleHeatmap arms={arms} spectrum={spectrum} />
    </section>
  );
}
