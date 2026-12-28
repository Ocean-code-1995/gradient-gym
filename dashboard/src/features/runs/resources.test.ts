import { it, expect } from "vitest";
import { series, values, readings, percent } from "./resources";
it("shows observed zero, absent devices and gaps separately", () => {
  const sample = {
    at: 100,
    replica: "a",
    cpu: 0,
    ram: { used: 18, total: 30 },
    gpus: [{ device: "d", used: 21118, total: 22614, utilization: 100 }],
  };
  expect(percent(values(sample, "d")[3])).toBe("93.4%");
  expect(values(sample, "missing")).toEqual([0, 60, null, null]);
  expect(series([sample, { ...sample, at: 120 }], "d")[1]).toEqual([
    105000,
    null,
    null,
    null,
    null,
  ]);
  expect(
    readings.safeParse({
      samples: [{ ...sample, cpu: 101 }],
      summary: null,
      truncated: false,
    }).success,
  ).toBe(false);
});
