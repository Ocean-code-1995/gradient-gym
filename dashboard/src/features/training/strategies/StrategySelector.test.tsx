// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, it, expect, vi } from "vitest";
import { StrategySelector } from "./StrategySelector";
import { recipe } from "../../../api/client";
import YAML from "yaml";
import source from "../../../../../configs/experiments/mbpp-sft.yaml?raw";

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});
it("only applies an explicit pinned mask, independently of names", () => {
  const base = YAML.parse(source);
  const config = recipe.parse({
    ...base,
    experiment: {
      ...base.experiment,
      name: "spectrum",
      run_name: null,
      tags: [],
    },
    execution: {
      ...base.execution,
      budget: null,
      training: null,
      evaluation: null,
    },
    evaluation: null,
    artifacts: {
      model: null,
      output_dir: null,
      save: { checkpoints: true, prepared_dataset: false },
    },
  });
  const s = {
    id: "b".repeat(64),
    names: ["x"],
    shapes: { x: [1] },
    mask: "abc",
    trainable: 1,
    total: 2,
    model: "Qwen/Qwen3-0.6B",
    revision: "a".repeat(40),
    policy: { strategy: "random" },
  };
  HTMLDialogElement.prototype.showModal = function () {
    this.open = true;
  };
  HTMLDialogElement.prototype.close = function () {
    this.open = false;
  };
  const edit = vi.fn((fn: (c: typeof config) => void) => fn(config));
  const view = () => (
    <StrategySelector
      config={config}
      change={edit}
      items={[s]}
      open={vi.fn()}
      loading={false}
      error={false}
    />
  );
  const { rerender } = render(view());
  expect(
    screen
      .getByRole("button", { name: /Full fine-tuning/ })
      .getAttribute("aria-pressed"),
  ).toBe("true");
  fireEvent.click(screen.getByRole("button", { name: /Spectrum/ }));
  expect(screen.getByText("No matching selections yet.")).toBeTruthy();
  fireEvent.click(screen.getByText("Cancel"));
  expect(edit).not.toHaveBeenCalled();
  vi.spyOn(window, "confirm").mockReturnValue(true);
  fireEvent.click(screen.getByRole("button", { name: /Random control/ }));
  fireEvent.click(screen.getByText(/bbbbbbbb/));
  rerender(view());
  expect(config.model.revision).toBe(s.revision);
  expect(config.training.selection).toMatchObject({
    strategy: "saved",
    id: s.id,
  });
  expect(
    screen
      .getByRole("button", { name: /Random control/ })
      .getAttribute("aria-pressed"),
  ).toBe("true");
});
