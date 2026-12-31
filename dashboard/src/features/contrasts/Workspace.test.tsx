// @vitest-environment jsdom
import { it, expect, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { CompareWorkspace } from "./Workspace";
import { comparison, views } from "./comparison";
import { samples } from "./Resources";
import { traces } from "./Training";
import { grouped } from "./Tasks";
import { report } from "../evaluation/report.fixture";

const arm = {
  config: { seed: 42 },
  metrics: { mean: 0 },
  series: [
    { step: 1, loss: 0 },
    { step: 2, eval_loss: 0.5 },
  ],
};
const response = {
  version: 1,
  arms: [arm, arm],
  lineage: "matched",
  checks: { objective: true, dataset: true, split: true },
  matches: [],
  damaged: [],
};
it("uses the URL to restore tabs, retaining display state without another request", async () => {
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async (url) =>
    Response.json(
      String(url).includes("benchmark/models")
        ? ["a", "b"].map((id) => ({
            id,
            label: "Model " + id,
            model: id,
            revision: "a".repeat(40),
            location: "Local",
            group: "g",
          }))
        : { ...response, report },
    ),
  );
  const client = new QueryClient();
  const view = (tab: string) => (
    <QueryClientProvider client={client}>
      <CompareWorkspace
        params={new URLSearchParams("r=a&c=b&view=" + tab)}
        token="test"
        rows={[]}
        open={() => {}}
      />
    </QueryClientProvider>
  );
  history.replaceState(null, "", "#compare?r=a&c=b&view=training");
  const page = render(view("training"));
  try {
    const training = await screen.findByRole("tab", { name: "Training" });
    expect(screen.getAllByRole("tab")).toHaveLength(views.length);
    expect(screen.getAllByRole("tabpanel")).toHaveLength(1);
    fireEvent.keyDown(training, { key: "ArrowRight" });
    expect(document.activeElement?.textContent).toBe("Performance");
    fireEvent.keyDown(training, { key: "End" });
    expect(document.activeElement?.textContent).toBe("Configuration");
    fireEvent.click(screen.getByText("Separate"));
    expect(location.hash).toContain("e=test");
    page.rerender(view("statistics&e=test"));
    expect(screen.getByText("Export Markdown")).toBeTruthy();
    page.rerender(view("training&e=test"));
    expect(screen.getByText("Separate").getAttribute("aria-pressed")).toBe(
      "true",
    );
    expect(fetch).toHaveBeenCalledTimes(2);
    fireEvent.click(screen.getByRole("tab", { name: "Resources" }));
    expect(location.hash).toContain("view=resources");
  } finally {
    page.unmount();
    fetch.mockRestore();
    client.clear();
  }
});
it("does not invent sparse points or jitter overlapping tasks", () => {
  const data = comparison.parse(response);
  expect(traces(data, ["A", "B"]).map((t) => t.points)).toEqual([
    [[1, 0]],
    [[2, 0.5]],
    [[1, 0]],
    [[2, 0.5]],
  ]);
  expect(
    grouped(
      [1, 2].map((task_id) => ({ task_id, base: 0.5, sft: 0.5, gain: 0 })),
    )[0],
  ).toHaveLength(2);
  expect(comparison.safeParse({ ...response, version: 2 }).success).toBe(false);
});
it("keeps device units and measured zeros, excluding unknown training windows", () => {
  const a = comparison.parse(response).arms[0];
  a.start = 50;
  a.duration = 100;
  a.resources = {
    summary: null,
    truncated: false,
    samples: [
      {
        at: 60,
        replica: "host",
        cpu: 0,
        ram: { used: 2 ** 30, total: 2 ** 31 },
        gpus: [],
      },
    ],
  };
  expect(samples(a, true, false)).toEqual([]);
  expect(samples(a, false, true)).toEqual([
    { at: 60, x: 10, values: [0, 1, null, null] },
  ]);
  a.duration = null;
  expect(samples(a, false, true)).toEqual([]);
  expect(samples(a, false, false)[0]?.x).toBe(10);
});
