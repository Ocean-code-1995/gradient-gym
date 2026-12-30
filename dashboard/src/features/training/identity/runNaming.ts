import { adapter } from "../strategies/lora/contract";
import type { Recipe } from "../../../api/client";
import { saved } from "../../useEditor";
import { withLabel } from "../../experiments/OutputLabel";
import { z } from "zod";

const full = z.object({ strategy: z.literal("full") });
/** Describe the selected policy rather than an output label or parameter share. */
export function suggestedRunName(c: Recipe): string | null {
  if (c.training.method !== "sft") return null;
  const selection = c.training.selection;
  const lora = adapter.safeParse(selection).data;
  if (lora) return "SFT · LoRA r" + lora.rank + " · Seed " + c.experiment.seed;
  const policy = saved.safeParse(selection).data?.policy;
  let strategy: string;
  switch (policy?.strategy) {
    case "full":
      strategy = "Full";
      break;
    case "spectrum":
      if (
        typeof policy.top_percent !== "number" ||
        !Number.isInteger(policy.top_percent) ||
        policy.top_percent < 1 ||
        policy.top_percent > 100
      )
        return null;
      strategy = "Spectrum " + policy.top_percent + "%";
      break;
    case "random":
      strategy = "Random control";
      break;
    case "block_range":
      strategy = "Block range";
      break;
    case "custom":
      strategy = "Custom";
      break;
    default:
      if (!full.safeParse(selection).success) return null;
      strategy = "Full";
  }
  return "SFT · " + strategy + " · Seed " + c.experiment.seed;
}
export function runLabel(c: Recipe) {
  return c.experiment.run_name ?? suggestedRunName(c);
}
export function freshRecipe(template: Recipe): Recipe {
  return {
    ...template,
    experiment: { ...template.experiment, name: "", run_name: null },
  };
}
/** Freeze the displayed labels for training only. The editable recipe keeps null for automatic. */
export function trainingSnapshot(c: Recipe): Recipe {
  return {
    ...withLabel(c),
    experiment: { ...c.experiment, run_name: runLabel(c) },
  };
}
