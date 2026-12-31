import { expect, it } from "vitest";
import { bins } from "./GradientRidges";
it("places exact zeros centrally and conserves tails", () => {
  const counts = Array(35).fill(0);
  counts[0] = 1;
  counts[33] = 1;
  counts[34] = 2;
  const series = bins({
    name: "weight",
    status: "measured",
    shape: [4],
    sample_size: 4,
    histogram: counts,
  });
  expect(series[17]?.share).toBe(0.5);
  expect(series.reduce((s, b) => s + b.count, 0)).toBe(4);
});
