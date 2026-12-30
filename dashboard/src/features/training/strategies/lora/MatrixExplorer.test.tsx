// @vitest-environment jsdom
import { expect, it } from "vitest";
import { render, fireEvent } from "@testing-library/react";
import { MatrixDiagram } from "./MatrixDiagram";
import { linkedRank } from "./RankControls";
import { balanced } from "./contract";
it("links both inner dimensions without rounding alpha", () => {
  expect(linkedRank(balanced, 32, true)?.alpha).toBe(64);
  expect(linkedRank(balanced, 32, false)?.alpha).toBe(32);
  expect(linkedRank({ ...balanced, alpha: 8 }, 3, true)).toBeNull();
  const view = render(
    <MatrixDiagram
      row={{ name: "q", family: "q_proj", block: 12, shape: [2048, 1024] }}
      rank={16}
      max={1024}
      preview={() => {}}
      commit={() => {}}
    />,
  );
  expect(view.getAllByText("r = 16")).toHaveLength(2);
  fireEvent.click(view.getByText("Explain matrix multiplication"));
  expect(view.getByLabelText("Column")).toBeTruthy();
  view.unmount();
});
