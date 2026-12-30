// @vitest-environment jsdom
import { afterEach, it, expect, vi } from "vitest";
import { render, cleanup, fireEvent, waitFor } from "@testing-library/react";
import { QueryClientProvider, QueryClient } from "@tanstack/react-query";
import { gainAxis } from "./GainIntervalChart";
import { Observations } from "./Observations";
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
  interpretation: "Positive gain",
  verdict: "Improvement",
  practical: true,
  alpha: 0.05,
  threshold: 2,
  histogram: [],
  subsets: [],
});
it("keeps zero, gain and visible thresholds in the chart domain", () => {
  for (const values of [
    [-100, -98],
    [0, 0],
    [-0.001, 0.001],
    [5, 7, 100],
  ]) {
    const { ticks, x } = gainAxis(values);
    expect(ticks).toContain(0);
    for (const v of values) expect(parseFloat(x(v))).toBeGreaterThan(0);
  }
});
it("only plots supported distributions and separates recovery from error rates", () => {
  const page = render(
    <EvidencePanels
      r={{
        ...report,
        behavior: {
          base: {
            tool_errors: 366,
            generations: 771,
            recovered: 111,
            tool_error_pct: 47.47,
            recovery_pct: 30.33,
          },
        },
      }}
    />,
  );
  expect(page.getByText(/111\/366 · 30.33%/)).toBeTruthy();
  expect(page.container.querySelectorAll(".ev-mark")).toHaveLength(0);
  expect(page.getByText("Minimum gain · +2.00 pp")).toBeTruthy();
  fireEvent.click(page.getByLabelText("Help for threshold"));
  expect(
    page.getByText(/smallest improvement you consider worthwhile/),
  ).toBeTruthy();
  fireEvent.click(page.getByLabelText(/Show minimum gain/));
  expect(page.queryByText("Minimum gain · +2.00 pp")).toBeNull();
  expect(page.getByText(report.interpretation)).toBeTruthy();
  expect(page.container.querySelector('[stroke-dasharray="2 4"]')).toBeNull();
});
it("labels a zero threshold without drawing a duplicate guide", () => {
  const page = render(<EvidencePanels r={{ ...report, threshold: 0 }} />);
  expect(page.getByText("Minimum gain · 0.00 pp")).toBeTruthy();
  expect(page.container.querySelector('[stroke-dasharray="2 4"]')).toBeNull();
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
  await page.findByText("+9.98 pp", { selector: "strong" });
  fireEvent.click(page.getByRole("button", { name: "Reliability" }));
  expect(page.getByText(/Agent reliability/).closest("section")?.hidden).toBe(
    false,
  );
  fireEvent.click(page.getByRole("button", { name: "Statistics" }));
  expect(page.getByText(/Robustness/).closest("section")?.hidden).toBe(false);
  fireEvent.click(page.getByText("Statistical settings & save"));
  expect(page.getByText(/6.10 pp to/)).toBeTruthy();
  expect(page.getByText(/direction only/)).toBeTruthy();
  expect(page.queryByLabelText("Seed")).toBeNull();
  expect(page.getByText("366")).toBeTruthy();
  expect(page.queryByText("Bootstrap means")).toBeNull();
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
        better: 1,
        worse: 1,
        tied: 0,
        tasks: [
          { task_id: 1, base: 0, sft: 1, gain: 1 },
          { task_id: 2, base: 1, sft: 0, gain: -1 },
        ],
        histogram: [{ low: -100, high: 100, count: 5000 }],
        subsets: [
          { size: 1, median_pp: 0, range_pp: [-100, 100], positive: 0.5 },
        ],
      }}
    />,
  );
  expect(page.getByText("Bootstrap means")).toBeTruthy();
  fireEvent.click(page.getByRole("button", { name: "Individual tasks" }));
  expect(page.container.querySelectorAll(".ev-mark").length).toBe(2);
  const table = page.getByLabelText("Paired task scores");
  expect(table.querySelector("td")?.textContent).toBe("2");
  fireEvent.click(page.getByText(/Gain ↑/));
  expect(table.querySelector("td")?.textContent).toBe("1");
  expect(page.getByText(/50.00% positive/)).toBeTruthy();
});

it("fetches a task page with the current session and displays one-based attempts", async () => {
  const fetch = vi.fn(async () =>
    Response.json({
      task: 7,
      total: 3,
      rows: [0, 1, 2].map((attempt) => ({ attempt, base: 0.5, sft: 1 })),
    }),
  );
  vi.stubGlobal("fetch", fetch);
  const page = render(
    <QueryClientProvider client={new QueryClient()}>
      <Observations
        task={7}
        token="session"
        r={{
          ...report,
          source: "task-level",
          tasks: [{ task_id: 7, base: 0.5, sft: 1, gain: 0.5 }],
        }}
      />
    </QueryClientProvider>,
  );
  expect(
    (await page.findByLabelText("Generation attempts")).querySelector("td")
      ?.textContent,
  ).toBe("1");
  expect(fetch).toHaveBeenCalledWith(
    expect.stringContaining("task=7"),
    expect.objectContaining({
      headers: expect.objectContaining({ "X-GG": "session" }),
    }),
  );
});
