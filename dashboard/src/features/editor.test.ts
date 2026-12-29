// @vitest-environment jsdom
import { expect, it } from "vitest";
import { toggleGroup } from "./useEditor";
it("selects mixed groups and clears complete groups without mutating the parent", () => {
  const parent = ["a", "c"];
  const cells = ["a", "b"].map((name) => ({
    name,
    block: 0,
    family: "q_proj",
  }));
  const added = toggleGroup(parent, cells);
  expect(added).toEqual(["a", "b", "c"]);
  expect(toggleGroup(added, cells)).toEqual(["c"]);
  expect(parent).toEqual(["a", "c"]);
});
