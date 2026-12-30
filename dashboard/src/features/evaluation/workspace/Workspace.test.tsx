// @vitest-environment jsdom
import { fireEvent, render, screen, cleanup } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { EvaluationWorkspace } from "./Workspace";
import type { Recipe } from "../../../api/client";
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});
it("opens the exact Spectrum pair, swaps and never dispatches on navigation", async () => {
  const name = "Qwen/Qwen3-0.6B";
  const base = "a".repeat(40);
  const source = "b".repeat(32);
  const label = "Qwen3-0.6B · SFT · Spectrum 25% · Seed 42";
  const fetch = vi.fn(() =>
    Promise.resolve(
      Response.json([
        {
          id: name + "@" + base,
          model: name,
          location: "Public Hub",
          label: "Original",
          revision: base,
          base,
        },
        {
          id: source,
          model: name,
          base,
          revision: "c".repeat(40),
          group: "experiment",
          location: "Local",
          label,
          course_blocker: "Course requires Jobs",
        },
      ]),
    ),
  );
  vi.stubGlobal("fetch", fetch);
  const config = {
    execution: { provider: "local" },
    experiment: {},
    artifacts: {},
  } as Recipe;
  render(
    <QueryClientProvider client={new QueryClient()}>
      <EvaluationWorkspace
        local={config}
        remote={config}
        token=""
        rows={[]}
        open={vi.fn()}
        source={source}
      />
    </QueryClientProvider>,
  );
  const field = (await screen.findByLabelText(
    "Candidate model",
  )) as HTMLSelectElement;
  expect(field.value).toBe(source);
  expect(field.selectedOptions[0]?.textContent).toContain(label);
  fireEvent.click(screen.getByText(/Swap/));
  expect(field.value).toBe(name + "@" + base);
  fireEvent.click(screen.getByText(/Swap/));
  fireEvent.click(screen.getByText(/Choose benchmark/));
  expect(
    screen.getByRole("button", { name: /Fundamentals/ }).matches(":disabled"),
  ).toBe(true);
  fireEvent.click(screen.getByText(/Choose compute/));
  expect(screen.getByText(/Review local evaluation/)).toBeTruthy();
  expect(fetch).toHaveBeenCalledTimes(1);
});
