import { useState } from "react";
import { bins, Ridge } from "./GradientRidges";
import type { Frame, Tensor } from "./frames";

function block(name: string) {
  return name.replace(/\.\d+\./, ".*.");
}
export function DistributionInspector({
  frames,
  current,
  focus,
  select,
  pause,
  other,
  labels,
}: {
  frames: Frame[];
  current: Frame;
  focus: string;
  select: (s: string) => void;
  pause: () => void;
  other: Frame | undefined;
  labels: string[];
}) {
  const [axis, group] = useState("Weight matrices"),
    [style, show] = useState("Ridges"),
    [filter, search] = useState(""),
    [pins, pin] = useState<string[]>([]);
  const sample = (t: Tensor) => t.histogram || t.percentiles;
  const target =
    current.rows.find((t) => t.name === focus) ?? current.rows.find(sample);
  if (!target) return <p>No samples at this step.</p>;
  const get = (f?: Frame) => f?.rows.find((r) => r.name === target.name);
  const peer = get(other);
  const compatible =
    peer &&
    peer.shape.join() === target.shape.join() &&
    peer.sample_seed === target.sample_seed &&
    peer.sample_size === target.sample_size;
  const records =
    axis === "Training steps"
      ? frames.map((f) => ({ name: "Step " + f.step, row: get(f) }))
      : axis === "Training runs"
        ? [
            { name: labels[0], row: target },
            { name: labels[1], row: compatible ? peer : undefined },
          ]
        : current.rows
            .filter((r) =>
              axis === "Transformer blocks"
                ? block(r.name) === block(target.name)
                : pins.includes(r.name) || r.name.includes(filter),
            )
            .sort(
              (a, b) =>
                Number(pins.includes(b.name)) - Number(pins.includes(a.name)),
            )
            .map((row) => ({ name: row.name, row }));
  const hist = frames.some((f) => f.rows.some((r) => r.histogram)),
    quant = frames.some((f) => f.rows.some((r) => r.percentiles));
  const modes = [
    ...(hist ? ["Ridges", "Density", "Histogram"] : []),
    ...(quant ? ["Percentiles"] : []),
  ];
  const mode = modes.includes(style) ? style : modes[0];
  return (
    <div
      onKeyDown={(e) => {
        if (e.key === "Escape") {
          show("Ridges");
          pause();
        }
      }}
    >
      <label>
        Across
        <select
          value={axis}
          onChange={(e) => {
            group(e.target.value);
            pause();
          }}
        >
          {[
            "Weight matrices",
            "Training steps",
            "Transformer blocks",
            ...(labels.length > 1 ? ["Training runs"] : []),
          ].map((s) => (
            <option key={s}>{s}</option>
          ))}
        </select>
      </label>
      {modes.map((s) => (
        <button
          key={s}
          aria-pressed={mode === s}
          onClick={() => {
            show(s);
            pause();
          }}
        >
          {s}
        </button>
      ))}
      <p>
        Signed gradients · negative ← zero → positive · power-of-two bins with
        tails · sample share 0–100% · violet = exact zero
      </p>
      <label>
        Focus
        <select
          value={target.name}
          onChange={(e) => {
            select(e.target.value);
            pause();
          }}
        >
          {current.rows.map((r) => (
            <option key={r.name}>{r.name}</option>
          ))}
        </select>
      </label>
      {axis === "Weight matrices" && (
        <input
          aria-label="Filter matrices"
          placeholder="Filter by block or family"
          value={filter}
          onChange={(e) => {
            search(e.target.value);
            pause();
          }}
        />
      )}
      <div style={{ maxHeight: 460, overflow: "auto" }}>
        {mode === "Histogram" ? (
          target.histogram ? (
            <table>
              <caption>
                {target.name} · step {current.step} · {target.sample_size}{" "}
                samples · seed {target.sample_seed}
              </caption>
              <thead>
                <tr>
                  <th>Interval</th>
                  <th>Count</th>
                  <th>Share</th>
                </tr>
              </thead>
              <tbody>
                {bins(target).map((b) => (
                  <tr key={b.label}>
                    <td>{b.label}</td>
                    <td>{b.count}</td>
                    <td>
                      <meter value={b.share} /> {(b.share * 100).toFixed(3)}%
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            "Histogram not recorded"
          )
        ) : (
          records.map(({ name, row }) => (
            <div key={name}>
              {axis === "Weight matrices" && row && (
                <button
                  aria-pressed={pins.includes(row.name)}
                  onClick={() => {
                    pause();
                    pin(
                      pins.includes(row.name)
                        ? pins.filter((x) => x !== row.name)
                        : [...pins, row.name],
                    );
                  }}
                >
                  Pin
                </button>
              )}
              <button
                style={{ width: "85%", textAlign: "left" }}
                onClick={() => {
                  pause();
                  if (row) {
                    select(row.name);
                    if (row.histogram) show("Histogram");
                  }
                }}
              >
                {name} · {row?.sample_size ?? "—"}
                {mode === "Percentiles" && row?.percentiles ? (
                  <span>
                    {" "}
                    ·{" "}
                    {row.percentiles
                      .map(
                        (x, i) =>
                          ["P05", "P50", "P95", "P99 |g|"][i] +
                          " " +
                          x.toPrecision(3),
                      )
                      .join(" · ")}
                  </span>
                ) : mode !== "Percentiles" && row?.histogram ? (
                  <Ridge row={row} density={mode === "Density"} />
                ) : (
                  <span>
                    {" "}
                    ·{" "}
                    {row?.status === "measured"
                      ? "Not sampled"
                      : (row?.status ?? "No compatible sample")}
                  </span>
                )}
              </button>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
