// @vitest-environment jsdom
import { it, expect, vi } from "vitest";
import { fireEvent, render } from "@testing-library/react";
import { balanced, type Projection } from "./contract";
import { PlacementMap } from "./PlacementMap";
import { ParameterBudget } from "./ParameterBudget";
it("inspects separately from toggling and sums rectangular shapes", () => {
  const rows: Projection[] = Array.from({ length: 28 }, (_, block) =>
    ["q", "v"].map((f): Projection => ({
      block,
      family: f + "_proj",
      name: block + "." + f + ".weight",
      shape: [f === "q" ? 2048 : 1024, 1024],
    })),
  ).flat();
  const edit = vi.fn(),
    inspect = vi.fn();
  const view = render(
    <>
      <PlacementMap
        rows={rows}
        value={balanced}
        edit={edit}
        inspect={inspect}
        selected=""
      />
      <ParameterBudget rows={rows} total={596000000} value={balanced} />
    </>,
  );
  expect(view.getByRole("progressbar").getAttribute("value")).toBe("2293760");
  const q = view.getByLabelText("Block 12 q_proj");
  fireEvent.focus(q);
  expect(inspect).toHaveBeenCalledWith("12.q.weight");
  expect(edit).not.toHaveBeenCalled();
  fireEvent.click(q);
  expect(edit.mock.calls[0]?.[0].targets.paths).toHaveLength(55);
  view.unmount();
});
