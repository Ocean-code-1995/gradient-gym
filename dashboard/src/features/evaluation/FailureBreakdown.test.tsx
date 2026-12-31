// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, fireEvent, cleanup } from "@testing-library/react";
import { it, afterEach, vi, expect } from "vitest";
import { FailureBreakdown } from "./FailureBreakdown";
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});
it("requires explicit disclosure and treats private output as plain text", async () => {
  const expires = Date.now() / 1000 + 1800;
  const fetcher = vi
    .fn()
    .mockResolvedValueOnce(
      Response.json({
        available: true,
        retained: true,
        expires,
        rows: [
          {
            role: "sft",
            index: 0,
            task_id: 15,
            attempt: 0,
            phase: "tests",
            passed: 2,
            total: 3,
            outcome: "incorrect",
          },
        ],
      }),
    )
    .mockResolvedValueOnce(
      Response.json({
        expires,
        text: "<script>test</script>",
        truncated: true,
      }),
    );
  vi.stubGlobal("fetch", fetcher);
  render(
    <QueryClientProvider client={new QueryClient()}>
      <FailureBreakdown
        token="test"
        id="run"
        reference="Base"
        candidate="Tuned"
      />
    </QueryClientProvider>,
  );
  fireEvent.click(await screen.findByText(/Task 15/));
  expect(fetcher).toHaveBeenCalledTimes(1);
  fireEvent.click(screen.getByText("Reveal candidate plain text"));
  expect((await screen.findByText("<script>test</script>")).tagName).toBe(
    "PRE",
  );
  expect(document.querySelector("pre script")).toBeNull();
  fireEvent.click(screen.getByText("Hide preview"));
  expect(screen.queryByText("<script>test</script>")).toBeNull();
});
