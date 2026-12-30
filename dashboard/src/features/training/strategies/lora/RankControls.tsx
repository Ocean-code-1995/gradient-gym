import type { Adapter } from "./contract";
export function linkedRank(value: Adapter, rank: number, lock: boolean) {
  const alpha = lock ? (value.alpha * rank) / value.rank : value.alpha;
  if (!Number.isSafeInteger(alpha) || alpha < 1) return null;
  return { ...value, rank, alpha };
}
export function RankControls({
  value,
  edit,
  max,
  locked,
  link,
  error,
}: {
  value: Adapter;
  edit: (a: Adapter) => void;
  max: number;
  locked: boolean;
  link: (v: boolean) => void;
  error: (s: string) => void;
}) {
  function update(rank: number) {
    const next = linkedRank(value, rank, locked);
    if (!next || rank < 1 || rank > max || !Number.isInteger(rank))
      return error(
        "Choose a valid rank with whole-number alpha or unlock scaling.",
      );
    edit(next);
  }
  return (
    <div>
      <label>
        Rank r
        <input
          type="range"
          min={1}
          max={Math.min(max, 128)}
          value={value.rank}
          onChange={(e) => update(+e.target.value)}
        />
      </label>
      <div className="lora-row">
        {[1, 4, 8, 16, 32, 64, 128]
          .filter((r) => r <= max)
          .map((r) => (
            <button
              type="button"
              key={r}
              aria-pressed={r === value.rank}
              onClick={() => update(r)}
            >
              {r}
            </button>
          ))}
      </div>
      <div className="lora-row">
        {(["rank", "alpha", "dropout"] as const).map((k) => (
          <label key={k}>
            {k}
            <input
              key={value[k]}
              type="number"
              defaultValue={value[k]}
              min={k === "dropout" ? 0 : 1}
              max={k === "dropout" ? 0.999999 : k === "rank" ? max : undefined}
              step={k === "dropout" ? "any" : 1}
              onBlur={(e) => {
                const input = e.currentTarget;
                if (!input.value || !input.validity.valid) {
                  input.value = String(value[k]);
                  return error("Invalid " + k);
                }
                if (k === "rank") update(+input.value);
                else edit({ ...value, [k]: +input.value });
              }}
            />
          </label>
        ))}
      </div>
      <p>Scaling α/r · {value.alpha / value.rank}×</p>
      <div className="lora-row">
        {[0.5, 1, 2, 4].map((s) => (
          <button
            type="button"
            key={s}
            disabled={!Number.isInteger(s * value.rank)}
            onClick={() => edit({ ...value, alpha: s * value.rank })}
          >
            {s}×
          </button>
        ))}
      </div>
      <label>
        <input
          type="checkbox"
          checked={locked}
          onChange={(e) => link(e.target.checked)}
        />{" "}
        Maintain scaling when changing rank
      </label>
    </div>
  );
}
