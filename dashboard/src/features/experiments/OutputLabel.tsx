import { adapter } from "../training/strategies/lora/contract";
import { saved } from "../useEditor";
import type { Recipe } from "../../api/client";

/** Derive labels from the actual input and policy, not the trainable fraction. */
export function suggestion(c: Recipe) {
  const model = c.model.name.split("/").at(-1)?.toLowerCase();
  const s = saved.safeParse(c.training.selection).data;
  const p = s?.policy;
  const lora = adapter.safeParse(c.training.selection).data;
  const suffix = lora
    ? "lora-r" + lora.rank
    : !s
      ? "full"
      : p?.strategy === "spectrum"
        ? "spectrum" + String(p.top_percent)
        : p?.strategy === "random"
          ? "random-seed" + String(p.seed)
          : "custom-" + s.id.slice(0, 8);
  return [
    model,
    c.data.dataset.endsWith(".jsonl") ? "local" : "mbpp",
    c.training.method ?? "sft",
    suffix,
  ].join("-");
}
export function OutputLabel({
  config,
  change,
}: {
  config: Recipe;
  change: (edit: (c: Recipe) => void) => void;
}) {
  const name = String(config.artifacts.checkpoint_name ?? "");
  const size = name.match(/\d+\.\d+b/i)?.[0];
  return (
    <div>
      <label>
        Checkpoint name
        <input
          maxLength={100}
          value={name}
          placeholder={suggestion(config)}
          onChange={(e) =>
            change(
              (c) => (c.artifacts.checkpoint_name = e.target.value || null),
            )
          }
        />
      </label>
      <button
        type="button"
        onClick={() => change((c) => (c.artifacts.checkpoint_name = null))}
      >
        Regenerate
      </button>
      <p>
        {name ? "Manual label" : "Automatic · " + suggestion(config)} · Names
        the output only. Does not select starting weights or create a
        repository.
      </p>
      {size &&
        !config.model.name.toLowerCase().includes(size.toLowerCase()) && (
          <p role="status">
            Label mentions {size}; starting model is {config.model.name}.
          </p>
        )}
    </div>
  );
}
export function withLabel(config: Recipe): Recipe {
  return config.artifacts.checkpoint_name
    ? config
    : {
        ...config,
        artifacts: { ...config.artifacts, checkpoint_name: suggestion(config) },
      };
}
