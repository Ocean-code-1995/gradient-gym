import { adapter, balanced } from "./lora/contract";
import { useRef, useState } from "react";
import type { Recipe } from "../../../api/client";
import { saved } from "../../useEditor";
import type { Named } from "../../Selections";
import { InfoHint } from "../../../ui/InfoHint";

const choices = [
  ["full", "Full fine-tuning", "Update all model parameters."],
  ["spectrum", "Spectrum", "Train selected weight matrices."],
  ["random", "Random control", "Use a saved random mask."],
  ["manual", "Manual selection", "Custom tensors or a block range."],
] as const;
type Strategy = (typeof choices)[number][0];
function group(selection: Named): Strategy {
  switch (selection.policy.strategy) {
    case "spectrum":
      return "spectrum";
    case "random":
      return "random";
    case "full":
      return "full";
    default:
      return "manual";
  }
}

/** Choose only concrete masks. Unresolved intent stays in the modal, outside the recipe. */
export function StrategySelector({
  config,
  change,
  items,
  open,
  loading,
  error,
}: {
  config: Recipe;
  change: (edit: (c: Recipe) => void) => void;
  items: Named[];
  open: (id: string) => void;
  loading: boolean;
  error: boolean;
}) {
  const lora = adapter.safeParse(config.training.selection).data;
  const pinned = /^[a-f0-9]{40}$/.test(String(config.model.revision));
  const current = saved.safeParse(config.training.selection).data;
  const active = current ? group(current) : "full";
  const [filter, setFilter] = useState<Strategy>("spectrum");
  const dialog = useRef<HTMLDialogElement>(null);
  const matches = items.filter(
    (s) => !s.label?.archived && group(s) === filter,
  );
  function apply(s?: Named) {
    if (!lora && current?.id === s?.id) {
      dialog.current?.close();
      return;
    }
    if (
      (lora ||
        current ||
        (s &&
          (config.model.name !== s.model ||
            config.model.revision !== s.revision))) &&
      !confirm(
        "Replace the current selection and starting weights? Your saved selection stays available.",
      )
    )
      return;
    change((c) => {
      c.training.selection = s
        ? { strategy: "saved", ...saved.parse(s) }
        : { strategy: "full" };
      if (s) {
        c.model.name = s.model;
        c.model.revision = s.revision;
      }
    });
    dialog.current?.close();
  }
  return (
    <section>
      <div className="objective">
        <strong>Supervised Fine-Tuning</strong>
        <span>DPO · planned</span>
        <span>GRPO · planned</span>
      </div>
      <p>
        Learn from demonstrations. The strategy determines which weights change.
      </p>
      <h2>
        Adaptation strategy <InfoHint topic="weights" />
      </h2>
      <div className="strategy-grid">
        {choices.map(([id, title, description]) => (
          <button
            key={id}
            type="button"
            aria-pressed={!lora && active === id}
            disabled={Boolean(config.model.parent) && id !== "full"}
            onClick={() => {
              if (id === "full") {
                apply();
                return;
              }
              setFilter(id);
              dialog.current?.showModal();
            }}
          >
            <strong>
              {title}
              {active === id ? " ✓" : ""}
            </strong>
            <span>{description}</span>
          </button>
        ))}
        <button
          type="button"
          disabled={!pinned || !!config.model.parent}
          aria-pressed={!!lora}
          onClick={() => {
            if (
              !lora &&
              (!current || confirm("Replace the saved mask with LoRA?"))
            )
              change((c) => {
                c.training.selection = balanced;
              });
          }}
        >
          <strong>LoRA adapters</strong>
          <span>Train low-rank factors on a frozen base.</span>
        </button>
      </div>
      <p>
        {config.model.parent
          ? "Continuing a checkpoint supports local full SFT only."
          : !pinned
            ? "For LoRA, select a downloaded revision under Starting weights."
            : "LoRA · apply your placement before review"}
      </p>
      <dialog ref={dialog} aria-labelledby="strategy-title">
        <h2 id="strategy-title">
          {choices.find(([id]) => id === filter)?.[1]}
        </h2>
        <p>
          Choose a saved selection to apply its pinned weights. Nothing changes
          until you choose.
        </p>
        <button onClick={() => dialog.current?.close()}>Cancel</button>
        {error ? (
          <p role="alert">Could not read saved selections.</p>
        ) : loading ? (
          <p>Loading selections…</p>
        ) : matches.length ? (
          matches.map((s) => (
            <button key={s.id} onClick={() => apply(s)}>
              {s.label?.name || String(s.policy.strategy)} · {s.model} ·{" "}
              {((100 * s.trainable) / s.total).toFixed(1)}% · {s.id.slice(0, 8)}
            </button>
          ))
        ) : (
          <p>No matching selections yet.</p>
        )}
        <button
          onClick={() => open(filter === "random" ? "selections" : "analysis")}
        >
          {filter === "random"
            ? "Generate a matched control"
            : "Open model analysis"}{" "}
          →
        </button>
      </dialog>
    </section>
  );
}
