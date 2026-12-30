// @vitest-environment jsdom
import { afterEach, it, expect, vi } from "vitest";
import { cleanup, render, screen, fireEvent } from "@testing-library/react";
import { DatasetSplitEditor } from "./DatasetSplitEditor";
import { edit, move, nearest } from "./splitEdits";
afterEach(cleanup);
const pair = { train: 0.9, validation: 0.1, test: 0 };
const triple = { train: 0.7, validation: 0.15, test: 0.15 };
it("preserves the fixed neighbor, rejects infeasible changes and handles ties", () => {
  expect(move(triple, "train", 75, false)).toEqual({
    ...triple,
    train: 0.75,
    validation: 0.1,
  });
  expect(move(triple, "test", 90, false)).toEqual({
    ...triple,
    test: 0.1,
    validation: 0.2,
  });
  expect(edit({ ...triple, test: 0.15555 }, "validation", 20, false)).toEqual({
    train: 0.64445,
    validation: 0.2,
    test: 0.15555,
  });
  expect(nearest(triple, 77.5, "test")).toBe("test");
  expect(edit(triple, "test", 31, false)).toBeUndefined();
  expect(edit(pair, "train", 0, false)).toBeUndefined();
  expect(edit(pair, "train", 100, true)).toBeUndefined();
  expect(edit(pair, "train", 100, false)?.validation).toBe(0);
});
it("uses one split for number, keyboard and preset without committing incomplete input", () => {
  const change = vi.fn();
  render(
    <DatasetSplitEditor
      value={pair}
      quick
      internal={false}
      onChange={change}
      pending={vi.fn()}
    />,
  );
  const input = screen.getByLabelText("Training %");
  fireEvent.change(input, { target: { value: "" } });
  expect(screen.getByRole("alert")).toBeTruthy();
  fireEvent.change(input, { target: { value: "80" } });
  expect(screen.getByDisplayValue("20")).toBeTruthy();
  expect(change).not.toHaveBeenCalled();
  fireEvent.blur(input);
  fireEvent.click(screen.getByText("80 / 20"));
  expect(change.mock.calls[0]).toEqual(change.mock.calls[1]);
  fireEvent.keyDown(screen.getByRole("slider"), { key: "ArrowRight" });
  expect(change).toHaveBeenLastCalledWith({
    train: 0.91,
    validation: 0.09,
    test: 0,
  });
});
it("previews a drag, cancels safely and commits a tap once", () => {
  const change = vi.fn();
  const { container } = render(
    <DatasetSplitEditor
      value={pair}
      quick
      internal={false}
      onChange={change}
      pending={vi.fn()}
    />,
  );
  const bar = container.querySelector<HTMLElement>(".split-track");
  if (!bar) throw Error("Missing split track");
  bar.setPointerCapture = vi.fn();
  bar.getBoundingClientRect = () => new DOMRect(0, 0, 100, 30);
  fireEvent.pointerDown(bar, { button: 0, pointerId: 1, clientX: 80 });
  fireEvent.pointerMove(bar, { pointerId: 1, clientX: 77 });
  expect(screen.getByDisplayValue("77")).toBeTruthy();
  fireEvent.pointerCancel(bar);
  expect(change).not.toHaveBeenCalled();
  fireEvent.pointerDown(bar, { button: 0, pointerId: 2, clientX: 80 });
  fireEvent.pointerUp(bar, { pointerId: 2, clientX: 80 });
  expect(change).toHaveBeenCalledExactlyOnceWith({
    train: 0.8,
    validation: 0.2,
    test: 0,
  });
});
it("preserves imported test groups until explicit conversion", () => {
  const onChange = vi.fn();
  const props = { value: triple, quick: false, pending: vi.fn(), onChange };
  const view = render(<DatasetSplitEditor {...props} internal />);
  expect(screen.getAllByRole("slider")).toHaveLength(2);
  fireEvent.keyDown(screen.getAllByRole("slider").at(-1) ?? document.body, {
    key: "ArrowRight",
  });
  expect(onChange).toHaveBeenCalledWith({
    train: 0.7,
    validation: 0.16,
    test: 0.14,
  });
  onChange.mockClear();
  view.rerender(<DatasetSplitEditor {...props} internal={false} />);
  expect(onChange).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText("Move test groups to training"));
  expect(onChange).toHaveBeenCalledExactlyOnceWith({
    train: 0.85,
    validation: 0.15,
    test: 0,
  });
});
