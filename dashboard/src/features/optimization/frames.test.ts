import { it, expect } from "vitest";
import { readings, frame } from "./frames";
it("requires complete nonzero contributions", () => {
  const shares = (weights: (number | undefined)[]) =>
    readings(
      frame.parse({
        step: 1,
        total: 1,
        elapsed: 0,
        interval: 1,
        dropped: 0,
        rows: weights.map((w, i) => ({
          name: String(i),
          status: w == null ? "missing" : "measured",
          shape: [1],
          contribution: w,
        })),
      }),
      "contribution",
    );
  expect(shares([1, 3]).get("0")).toBe(0.25);
  expect(shares([1, undefined]).get("0")).toBeUndefined();
  expect(shares([0]).get("0")).toBeUndefined();
});
