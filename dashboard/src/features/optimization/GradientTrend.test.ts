// @vitest-environment jsdom
import { expect, it } from "vitest";
import { summarize } from "./GradientTrend";
it("counts distinct observed updates without inferring clipping", () => {
  expect(
    summarize([
      { step: 2, grad_norm: 0 },
      { step: 2, loss: 1 },
    ]),
  ).toMatchObject({ n: 1, median: 0, clipping: "Unknown" });
  expect(
    summarize(
      [0, 1, 2].map((grad_norm, step) => ({
        grad_norm,
        step,
        above_limit: Number(grad_norm > 1),
      })),
    ),
  ).toMatchObject({ median: 1, clipping: "1/3 above limit" });
});
