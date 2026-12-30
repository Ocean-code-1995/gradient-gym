// @vitest-environment jsdom
import { expect, it, vi, afterEach } from "vitest";
import { resolveStart, trainingSource } from "./newRunSource";
import { config } from "./fixture";
afterEach(() => vi.unstubAllGlobals());
it("keeps copies unsaved and preserves server-cleared outputs and lineage", async () => {
  const copy = structuredClone(config);
  copy.experiment.copied_from = "source";
  copy.experiment.run_name = "Copy · source";
  copy.artifacts.checkpoint_name = null;
  const request = vi.fn(async () =>
    Response.json({
      id: "copy",
      generation: 0,
      recipe: copy,
      profile: "quick",
    }),
  );
  vi.stubGlobal("fetch", request);
  const result = await resolveStart(
    { kind: "copy", id: "source" },
    config,
    "  Other ",
    "token",
  );
  expect(result.item).toBeUndefined();
  expect(result.recipe.experiment).toMatchObject({
    name: "Other",
    copied_from: "source",
    run_name: "Copy · source",
  });
  expect(result.recipe.artifacts.checkpoint_name).toBeNull();
  expect(request).toHaveBeenCalledOnce();
  expect(
    [
      "run",
      "training",
      "resume",
      "probe",
      "prepare",
      "evaluation",
      "inspect",
      "baseline",
    ].filter(trainingSource),
  ).toEqual(["run", "training", "resume"]);
});
it("never mutates a saved snapshot when changing groups", async () => {
  const draft = {
    recipe: config,
    generation: 3,
    id: "abc",
    profile: "quick" as const,
  };
  const result = await resolveStart(
    { kind: "draft", draft },
    config,
    "new",
    "t",
  );
  expect(result.item).toBe(draft);
  expect(draft.recipe.experiment.name).not.toBe("new");
  expect(result.recipe.experiment.name).toBe("new");
  await expect(
    resolveStart({ kind: "scratch" }, config, " ", "t"),
  ).rejects.toThrow("experiment");
});
