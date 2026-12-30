import type { Recipe } from "../../../api/client";
export function DataStep({
  config,
  change,
  open,
  profile,
}: {
  config: Recipe;
  change: (edit: (c: Recipe) => void) => void;
  open: (key: string) => void;
  profile: string;
}) {
  const split = config.data.split;
  return (
    <section>
      <h2>Training data</h2>
      <div className="grid">
        <label>
          Dataset · MBPP course or JSONL under data/
          <input
            value={config.data.dataset}
            onChange={(e) => change((c) => (c.data.dataset = e.target.value))}
          />
        </label>
        <label>
          Validation % · grouped by task
          <input
            type="number"
            min="0"
            max="99"
            value={Number((config.data.split.validation * 100).toFixed(6))}
            onChange={(e) =>
              change((c) => {
                const v = +e.target.value / 100;
                c.data.split.validation = v;
                if (v === 0) c.training.eval_steps = null;
                c.data.split.train = Number(
                  (1 - v - Number(c.data.split.test ?? 0)).toFixed(8),
                );
              })
            }
          />
        </label>
      </div>
      <p>
        Grouped by {String(split.group_by ?? "task_id")} · split seed{" "}
        {String(split.seed ?? "default")} · train{" "}
        {Number(
          (
            Number(
              split.train ?? 1 - split.validation - Number(split.test ?? 0),
            ) * 100
          ).toFixed(4),
        )}
        % · test {Number(split.test ?? 0) * 100}%
      </p>
      <p>
        Assistant tokens only · TRL negative log likelihood. Change advanced
        split settings in YAML.
      </p>
      {!split.validation && <p>No validation split or validation loss.</p>}
      {profile === "quick" && (
        <p>
          Quick limits groups after splitting. These ratios describe the source
          split.
        </p>
      )}
      <button onClick={() => open("datasets")}>Inspect datasets</button>
    </section>
  );
}
