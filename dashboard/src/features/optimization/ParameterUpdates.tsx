import { Plot } from "../contrasts/Plot";
import type { Frame, Tensor } from "./frames";
export function hasUpdate(t: Tensor) {
  return (
    t.update_rms != null || t.relative_change != null || t.zero_denominator
  );
}
export function ParameterUpdates({
  frames,
  current,
  focus,
  select,
  role,
}: {
  frames: Frame[];
  current: Frame;
  focus: string;
  select: (s: string) => void;
  role: number;
}) {
  const names = Array.from(
    new Set(frames.flatMap((f) => f.rows.filter(hasUpdate).map((t) => t.name))),
  );
  const name = names.includes(focus) ? focus : names[0];
  const lookup = (f: Frame) => f.rows.find((r) => r.name === name);
  const row = lookup(current);
  if (!name) return <p>No recorded updates for this run.</p>;
  return (
    <div>
      <label>
        Parameter{" "}
        <select value={name} onChange={(e) => select(e.target.value)}>
          {names.map((n) => (
            <option key={n}>{n}</option>
          ))}
        </select>
      </label>
      <p>
        Sampled optimizer step · {row?.sample_size ?? "—"} coordinates ·{" "}
        {row?.precision ?? "—"} · LoRA factors are measured separately, not as
        their product.
      </p>
      {(["update_rms", "relative_change"] as const).map((k) => {
        const title = k === "update_rms" ? "RMS change" : "Relative change (%)";
        const factor = k === "update_rms" ? 1 : 100;
        const points = frames.map((f): [number, number | null] => {
          const v = lookup(f)?.[k];
          return [f.step, v == null ? null : v * factor];
        });
        return (
          <div key={k}>
            <h4>
              {title} · step {current.step}:{" "}
              {row?.[k] != null
                ? (row[k] * factor).toPrecision(4)
                : k === "relative_change" && row?.zero_denominator
                  ? "Undefined · zero starting norm"
                  : "Not recorded"}
            </h4>
            {points.some((p) => p[1] != null) && (
              <Plot
                x="Optimizer update"
                y={title}
                traces={[{ role, name: title, points }]}
              />
            )}
          </div>
        );
      })}
    </div>
  );
}
