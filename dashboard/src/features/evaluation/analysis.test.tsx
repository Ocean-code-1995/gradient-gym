// @vitest-environment jsdom
import { afterEach, it, expect, vi } from "vitest";
import { render, cleanup, fireEvent, waitFor } from "@testing-library/react";
import { QueryClientProvider, QueryClient } from "@tanstack/react-query";
import { Analysis } from "./Analysis";
import { analysis } from "./evidenceSchema";
import { EvidencePanels } from "./EvidencePanels";

const report = analysis.parse({
  version: 1,
  evaluation_id: "test",
  settings: {
    seed: 42,
    significance_level: 0.05,
    minimum_effect_pp: 2,
    bootstrap: { enabled: true, n_resamples: 5000, confidence_level: 0.95 },
    sign_test: { enabled: true, alternative: "two-sided" },
    permutation_test: { enabled: true, n_permutations: 10000 },
    subsampling: {
      enabled: true,
      n_resamples: 5000,
      fractions: [0.5],
      replacement: false,
    },
  },
  markdown: "example",
  source: "aggregate",
  profile: "Fundamentals",
  interval_source: "Course report",
  base: 0.4851,
  sft: 0.5848,
  gain_pp: 9.98,
  relative_pct: 20.57,
  interval_pp: [6.1, 13.82],
  confidence: 0.95,
  better: 94,
  worse: 47,
  tied: 116,
  attempts: 3,
  tasks: [],
  behavior: { base: { tool_errors: 366 }, sft: { tool_errors: 252 } },
  sign_p: 0.00009334,
  permutation_p: null,
  win_rate: 2 / 3,
  ratio: 2,
  verdict: "Improvement",
  practical: true,
  alpha: 0.05,
  threshold: 2,
  histogram: [],
  subsets: [],
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});
it("previews aggregate evidence without pretending to have pairs and saves only by request", async () => {
  const fetch = vi.fn(async (url: string, init: RequestInit) =>
    Response.json({
      ...report,
      settings: JSON.parse(String(init.body))?.statistics ?? report.settings,
      path: url.includes("persist=true") ? "saved" : undefined,
    }),
  );
  vi.stubGlobal("fetch", fetch);
  const page = render(
    <QueryClientProvider client={new QueryClient()}>
      <Analysis id="test" token="session" />
    </QueryClientProvider>,
  );
  await page.findByText("+9.98 pp");
  expect(page.getByText(/6.10 pp to/)).toBeTruthy();
  expect(page.getByText(/direction only/)).toBeTruthy();
  expect(page.queryByLabelText("Seed")).toBeNull();
  expect(page.getByText("366")).toBeTruthy();
  expect(page.getByText(/Course interval fixed/)).toBeTruthy();
  fireEvent.change(page.getByLabelText(/Minimum gain/), {
    target: { value: "4" },
  });
  expect(page.getByText("Save new analysis").hasAttribute("disabled")).toBe(
    true,
  );
  fireEvent.click(page.getByText("Preview changes"));
  await waitFor(() =>
    expect(page.getByText("Save new analysis").hasAttribute("disabled")).toBe(
      false,
    ),
  );
  expect(fetch.mock.calls.every(([url]) => !url.includes("persist"))).toBe(
    true,
  );
  fireEvent.click(page.getByText("Save new analysis"));
  await page.findByText("Saved: saved");
  expect(
    JSON.parse(String(fetch.mock.calls.at(-1)?.[1].body)).statistics
      .minimum_effect_pp,
  ).toBe(4);
});
it("orders regressions first and renders resampled evidence", () => {
  const page = render(
    <EvidencePanels
      r={{
        ...report,
        source: "task-level",
        tasks: [
          { task_id: 1, base: 0, sft: 1, gain: 1 },
          { task_id: 2, base: 1, sft: 0, gain: -1 },
        ],
        histogram: [{ low: -100, high: 100, count: 4 }],
        subsets: [
          { size: 1, median_pp: 0, range_pp: [-100, 100], positive: 0.5 },
        ],
      }}
    />,
  );
  const table = page.getByLabelText("Paired task scores");
  expect(table.querySelector("td")?.textContent).toBe("2");
  fireEvent.click(page.getByText(/Gain ↑/));
  expect(table.querySelector("td")?.textContent).toBe("1");
  expect(page.getByText(/50.00% positive/)).toBeTruthy();
});
