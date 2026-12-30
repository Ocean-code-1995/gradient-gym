import type { Recipe } from "../../../api/client";
import { duplicateRun, type Draft } from "../../experiments/drafts";
import { freshRecipe } from "../identity/runNaming";

export type Source =
  | { kind: "scratch" }
  | { kind: "draft"; draft: Draft }
  | { kind: "copy"; id: string };
export type EditorStart = {
  recipe: Recipe;
  profile: string;
  item: Draft | undefined;
};

export function trainingSource(action: string) {
  return ["training", "run", "resume"].includes(action);
}

/** Preserve the original saved snapshot for dirty tracking; never inherit a run's output identity. */
export async function resolveStart(
  source: Source,
  template: Recipe,
  name: string,
  token: string,
): Promise<EditorStart> {
  const group = name.trim();
  if (!group) throw Error("Enter an experiment name.");
  const item = source.kind === "draft" ? source.draft : undefined;
  const inputs =
    source.kind === "copy" ? await duplicateRun(source.id, token) : item;
  const recipe = structuredClone(inputs?.recipe ?? freshRecipe(template));
  recipe.experiment.name = group;
  return { recipe, profile: inputs?.profile ?? "smoke", item };
}
