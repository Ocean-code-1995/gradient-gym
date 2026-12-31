// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, fireEvent, cleanup } from "@testing-library/react";
import { afterEach, it, expect, vi } from "vitest";
import { ScoringRecovery } from "./ScoringRecovery";
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});
it("requires a successful recheck and an explicit local retry", async () => {
  const open = vi.fn();
  const calls: string[] = [];
  vi.stubGlobal("fetch", async (url: string) => {
    calls.push(url);
    return new Response(
      JSON.stringify({
        source: "run",
        completed: 1132,
        total: 1542,
        rescore: true,
        failure: {
          role: "sft",
          task: 131,
          attempt: 2,
          reason: "Sandbox stopped",
        },
        ...(url.includes("/retry")
          ? { state: "running", attempt: "child" }
          : { state: url.includes("/check") ? "ready" : "cached" }),
      }),
    );
  });
  render(
    <QueryClientProvider client={new QueryClient()}>
      <ScoringRecovery token="t" open={open} id="run" />
    </QueryClientProvider>,
  );
  expect(
    (await screen.findByText("Retry scoring locally")).hasAttribute("disabled"),
  ).toBe(true);
  expect(
    screen.getByText(/Candidate · Task 131 · Attempt 2: Sandbox stopped/),
  ).toBeTruthy();
  expect(screen.getByText(/Resume at answer 1133/)).toBeTruthy();
  fireEvent.click(screen.getByText("Recheck Docker"));
  await screen.findByText(/Local scoring · ready/);
  fireEvent.click(screen.getByText("Retry scoring locally"));
  await vi.waitFor(() => expect(open).toHaveBeenCalledWith("child"));
  expect(calls.every((x) => x.includes("/scoring/"))).toBe(true);
});
