// @vitest-environment jsdom
import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import type { Run } from "../../../api/client";
import { BenchmarkProgress } from "./BenchmarkProgress";
it("keeps provider completion separate from scoring and identifies reused results", () => {
  const run = {
    status: "running",
    remote: { released: true },
    design: {
      reuse: "digest",
      candidate: { label: "Qwen3 · Spectrum" },
      reference: { label: "Qwen3 · Original" },
    },
    events: [],
  } as unknown as Run;
  const { rerender } = render(<BenchmarkProgress run={run} />);
  expect(screen.getByText(/scoring pending/)).toBeTruthy();
  expect(screen.getByText(/Reused verified/)).toBeTruthy();
  expect(screen.queryByRole("progressbar")).toBeNull();
  rerender(
    <BenchmarkProgress
      run={{
        ...run,
        events: [
          {
            version: 1,
            run_id: "id",
            id: 1,
            stage: "scoring",
            step: 4,
            total: 8,
          },
        ],
      }}
    />,
  );
  expect(screen.getByRole("progressbar").getAttribute("value")).toBe("4");
  expect(screen.getByText(/Scoring locally/)).toBeTruthy();
});
