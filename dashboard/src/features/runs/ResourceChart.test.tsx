// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { ResourceChart } from "./ResourceChart";
const chart = vi.hoisted(() => ({
  setOption: vi.fn(),
  dispose: vi.fn(),
  resize: vi.fn(),
}));
vi.mock("echarts/core", () => ({ use: vi.fn(), init: () => chart }));
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("links focus, hover and visibility to named lines without losing missing readings", () => {
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      disconnect() {}
    },
  );
  vi.stubGlobal("matchMedia", () => ({ removeEventListener: vi.fn() }));
  vi.stubGlobal("requestAnimationFrame", (fn: FrameRequestCallback) => {
    fn(0);
    return 1;
  });
  vi.stubGlobal("cancelAnimationFrame", vi.fn());
  const rows = [
    { at: 1, replica: "host", cpu: 30, ram: { used: 1, total: 2 }, gpus: [] },
  ];
  const { unmount } = render(
    <ResourceChart rows={rows} device="" theme="dark" />,
  );
  const options = () => chart.setOption.mock.calls.at(-1)?.[0];
  expect(
    options().series.map(
      (s: { lineStyle: { type: string } }) => s.lineStyle.type,
    ),
  ).toEqual(["solid", "dashed", "solid", "dashed"]);
  expect(options().series[2].data).toEqual([[1000, null]]);
  expect(options().tooltip.valueFormatter(null)).toBe("—");
  const buttons = screen.getAllByRole("button");
  const cpu = screen.getByRole("button", { name: /CPU/ });
  const ram = screen.getByRole("button", { name: /^RAM/ });
  fireEvent.focus(cpu);
  expect(options().series[0].lineStyle.width).toBe(3);
  fireEvent.pointerEnter(ram);
  expect(options().series[0].lineStyle.opacity).toBeLessThan(1);
  fireEvent.pointerLeave(ram);
  fireEvent.blur(cpu);
  fireEvent.click(cpu);
  expect(cpu.getAttribute("aria-pressed")).toBe("false");
  expect(options().series[0].name).toBe("RAM");
  buttons.slice(1).forEach((b) => fireEvent.click(b));
  expect(screen.getByRole("status").textContent).toContain("All lines hidden");
  fireEvent.click(cpu);
  expect(options().series).toHaveLength(1);
  unmount();
  expect(chart.dispose).toHaveBeenCalled();
});
