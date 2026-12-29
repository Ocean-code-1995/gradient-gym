import { expect, it } from "vitest";
import { flatten, report } from "./contrast";
it("keeps zeros, null and missing metrics distinct", () => {
  const item = {
    id: "a",
    reason: "Course summary only",
    status: "succeeded",
    metrics: { seconds: 0, peak: null },
  };
  const data = report.parse({
    rows: [item],
    reference: "a",
    method: "paired-task-v1",
  });
  expect(data.rows[0]?.metrics?.seconds).toBe(0);
  expect(data.rows[0]?.metrics?.peak).toBeNull();
  expect(data.rows[0]?.metrics?.reward).toBeUndefined();
  expect(data.rows[0]?.paired).toBeUndefined();
});
it("preserves the effective strategy and edited mask details", () => {
  expect(
    flatten({ training: { selection: { strategy: "custom", added: ["a"] } } }),
  ).toEqual({
    "training.selection.strategy": '"custom"',
    "training.selection.added": '["a"]',
  });
});
