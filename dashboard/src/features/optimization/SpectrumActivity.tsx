import { useState } from "react";
import type { Data } from "../contrasts/comparison";
export type Overlay = NonNullable<Data["spectrum"]>;
/** Restrict the scatter and rank statistic to one family on the verified Full arm. */
export function SpectrumActivity({
  data,
  inspect,
}: {
  data: Overlay;
  inspect: (name: string) => void;
}) {
  const names = Object.keys(data.groups);
  const [family, set] = useState("");
  const key = family && data.groups[family] ? family : names[0];
  const group = key ? data.groups[key] : undefined;
  if (!group) return null;
  const points = group.points;
  const maxX = Math.max(...points.map((p) => p.snr)) || 1,
    maxY = Math.max(...points.map((p) => p.rms)) || 1;
  return (
    <section>
      <h3>Spectrum analysis · exploratory</h3>
      <p>
        Full SFT ({data.role ? "candidate" : "reference"}) · median pre-clip RMS
        over {data.captures} sampled steps. Later gradients reflect evolving
        weights. Association does not establish task improvement.
      </p>
      <label>
        Family{" "}
        <select value={key} onChange={(e) => set(e.target.value)}>
          {names.map((n) => (
            <option key={n}>{n}</option>
          ))}
        </select>
      </label>
      <p>
        Spearman ρ {group.rho?.toFixed(3) ?? "unavailable"} · {points.length} /{" "}
        {group.eligible} eligible matrices with complete observations
      </p>
      {points.length > 0 && (
        <>
          <p>● Spectrum selected · ○ eligible but excluded</p>
          <svg
            viewBox="0 0 520 210"
            style={{ maxWidth: 780, width: "100%" }}
            aria-label="Pretrained SNR versus median Full SFT gradient RMS"
          >
            <path d="M90 24V170H490" stroke="currentColor" fill="none" />
            <g fill="currentColor" fontSize="11">
              <text x="8" y="14">
                Median RMS
              </text>
              <text x="8" y="33">
                {maxY.toPrecision(3)}
              </text>
              <text x="78" y="184">
                0
              </text>
              <text x="220" y="199">
                Pretrained SNR
              </text>
              <text x="448" y="185">
                {maxX.toPrecision(3)}
              </text>
            </g>
            {points.map((p) => (
              <circle
                key={p.name}
                cx={90 + (395 * p.snr) / maxX}
                cy={170 - (140 * p.rms) / maxY}
                r={5}
                stroke="currentColor"
                fill={p.selected ? "currentColor" : "transparent"}
                onClick={() => inspect(p.name)}
              >
                <title>
                  {p.name} · SNR {p.snr} · RMS {p.rms}
                </title>
              </circle>
            ))}
          </svg>
          <details>
            <summary>Inspect matrices</summary>
            <table>
              <thead>
                <tr>
                  <th>Matrix</th>
                  <th>SNR</th>
                  <th>RMS</th>
                  <th>Selected</th>
                </tr>
              </thead>
              <tbody>
                {points.map((p) => (
                  <tr key={p.name}>
                    <td>
                      <button onClick={() => inspect(p.name)}>{p.name}</button>
                    </td>
                    <td>{p.snr}</td>
                    <td>{p.rms}</td>
                    <td>{p.selected ? "Yes" : "No"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </details>
        </>
      )}
    </section>
  );
}
