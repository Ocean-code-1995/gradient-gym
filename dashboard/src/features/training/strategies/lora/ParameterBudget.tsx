import type { Adapter, Projection } from "./contract";
import { targetNames } from "./PlacementMap";
export function ParameterBudget({
  rows,
  total,
  value,
}: {
  rows: Projection[];
  total: number;
  value: Adapter;
}) {
  const selected = targetNames(rows, value);
  const count = rows
    .filter((m) => selected.has(m.name.replace(/\.weight$/, "")))
    .reduce((sum, m) => sum + value.rank * (m.shape[0] + m.shape[1]), 0);
  return (
    <div>
      <h3>Parameter budget · model-wide</h3>
      <p>
        {count.toLocaleString()} trainable · {total.toLocaleString()} frozen ·{" "}
        {((100 * count) / total).toFixed(3)}% of base
      </p>
      <progress
        aria-label="Adapter parameters relative to base"
        value={count}
        max={Math.max(total, count)}
      />
      <p>
        {((count * 2) / 1e6).toFixed(2)} MB of BF16 adapter tensors · excludes
        gradients, optimizer, activations and the base model. Not a VRAM
        prediction.
      </p>
      <details>
        <summary>Inspect {selected.size} exact targets</summary>
        {[...selected].sort().map((s) => (
          <p key={s}>
            <code>{s}</code>
          </p>
        ))}
      </details>
    </div>
  );
}
