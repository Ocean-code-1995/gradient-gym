// @vitest-environment jsdom
import { it, expect } from "vitest";
import { render, fireEvent } from "@testing-library/react";
import { groupSteps } from "./timeline";
import { RunTimeline } from "./RunTimeline";
import { event } from "../../api/client";
it("replays 21 records without discarding sparse observations", () => {
  const rows = [
    { stage: "deployment" },
    { device: "gpu" },
    { device: "cuda:0" },
    { detail: "<script>unsafe</script>" },
    ...Array.from({ length: 10 }, (_, i) => [
      { step: i + 1, loss: 0 },
      ...(i % 2 ? [{ step: i + 1, eval_loss: 0 }] : []),
    ]).flat(),
    { train_samples_per_second: 1 },
    { stage: "complete" },
  ].map((row, i) =>
    event.parse({
      id: i + 1,
      stage: "training",
      version: 1,
      run_id: "a",
      ...row,
    }),
  );
  const groups = groupSteps(rows);
  expect(groups).toHaveLength(10);
  expect(groups.filter((g) => g.values.eval_loss === 0)).toHaveLength(5);
  expect(groups[7]?.entries.map((e) => e.id)).toEqual([15, 16]);
  expect(
    groupSteps([...rows, ...rows.map((e) => ({ ...e, attempt: "retry" }))]),
  ).toHaveLength(20);
  const ui = render(<RunTimeline events={rows} />);
  expect(ui.container.querySelector("script")).toBeNull();
  fireEvent.click(ui.getByText("Metrics"));
  expect(ui.getByText("#15, #16")).toBeTruthy();
  fireEvent.change(ui.getByLabelText("Filter events"), {
    target: { value: "validation" },
  });
  expect(ui.container.querySelectorAll("tbody tr")).toHaveLength(5);
  ui.unmount();
});
