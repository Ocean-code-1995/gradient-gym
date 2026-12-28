// @vitest-environment jsdom
import { it, expect } from "vitest";
import { render } from "@testing-library/react";
import { EvaluationProgress, courseGain } from "./EvaluationProgress";
import { event } from "../../api/client";
it("uses the reported paired gain instead of subtracting rounded scores", () => {
  expect(
    courseGain(
      { base: 0.4851, sft: 0.5848 },
      "[compare] /models/sft - /models/base: +0.0998 [0.0610, 0.1382]",
    ),
  ).toBe(0.0998);
});
it("never promotes an interim score or a failed job", () => {
  const remote = {
    account: "a",
    job_id: "j",
    state: "RUNNING",
    cancel_pending: false,
    released: false,
    repo: null,
    stage: "evaluation" as const,
    sku: "l4",
    gpu: "L4",
    minutes: 60,
    hourly: 1,
    exposure: 1,
    bucket: "b",
    comparison: "example",
    scores: { base: 0.5, sft: 0.6 },
  };
  const events = [
    event.parse({
      version: 1,
      id: 1,
      run_id: "r",
      stage: "course_progress",
      arm: "base",
      done: 25,
      total: 771,
      running_mean: 0,
    }),
  ];
  const page = (status: string) => (
    <EvaluationProgress
      id="r"
      events={events}
      remote={remote}
      status={status}
    />
  );
  const ui = render(page("running"));
  expect(ui.getByText(/0.00% · partial/)).toBeTruthy();
  expect(ui.queryByText("Gain")).toBeNull();
  ui.rerender(page("failed"));
  expect(ui.getByText("No verified comparison.")).toBeTruthy();
  ui.rerender(page("succeeded"));
  expect(ui.getByText("Export course report")).toBeTruthy();
  ui.unmount();
});
