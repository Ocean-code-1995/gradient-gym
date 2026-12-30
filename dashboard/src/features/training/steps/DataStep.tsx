import { DatasetSplitEditor } from "../../data/split/DatasetSplitEditor";
import type { Recipe } from "../../../api/client";
export function DataStep({
  config,
  change,
  open,
  pending,
  limits,
  profile,
}: {
  config: Recipe;
  change: (edit: (c: Recipe) => void) => void;
  open: (key: string) => void;
  pending: (busy: boolean) => void;
  limits:
    | { train_groups: number | null; validation_groups: number | null }
    | undefined;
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
      </div>
      <DatasetSplitEditor
        key={JSON.stringify([
          config.data.dataset,
          profile,
          config.execution.provider,
        ])}
        pending={pending}
        internal={
          config.execution.provider === "local" &&
          config.data.dataset.endsWith(".jsonl")
        }
        quick={profile === "quick"}
        value={{
          train: Number(
            split.train ?? 1 - split.validation - Number(split.test ?? 0),
          ),
          validation: split.validation,
          test: Number(split.test ?? 0),
        }}
        onChange={(next) =>
          change((c) => {
            Object.assign(c.data.split, next);
            if (!next.validation) c.training.eval_steps = null;
          })
        }
      />
      <p>
        Grouped by {String(split.group_by ?? "task_id")} · split seed{" "}
        {String(split.seed ?? "default")}
      </p>
      <details>
        <summary>View split details</summary>Whole tasks are reserved for each
        holdout, rounding up. The rest go to training. Counts are not verified
        here.
      </details>
      <p>
        Assistant tokens only · TRL negative log likelihood. Change advanced
        split settings in YAML.
      </p>
      {!split.validation && <p>No validation split or validation loss.</p>}
      {profile === "quick" && (
        <p>
          Quick limits groups after splitting.{" "}
          {limits && limits.train_groups !== null && (
            <>
              Required: {limits.train_groups} training and{" "}
              {limits.validation_groups} validation groups.{" "}
            </>
          )}{" "}
          These ratios describe the source split.
        </p>
      )}
      <button onClick={() => open("datasets")}>Inspect datasets</button>
    </section>
  );
}
