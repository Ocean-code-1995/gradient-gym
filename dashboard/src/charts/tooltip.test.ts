// @vitest-environment jsdom
import { expect, it, vi } from "vitest";
import { init, use } from "echarts/core";
import { LineChart } from "echarts/charts";
import { GridComponent, TooltipComponent } from "echarts/components";
import { SVGRenderer } from "echarts/renderers";
import { chartTooltip } from "./tooltip";

use([LineChart, GridComponent, TooltipComponent, SVGRenderer]);

it("renders validation hover text and its background with paired theme tokens", async () => {
  const { readFileSync } = await vi.importActual<{
    readFileSync(path: string, encoding: "utf8"): string;
  }>("node:fs");
  const style = document.createElement("style");
  style.textContent =
    readFileSync("src/themes.css", "utf8") +
    readFileSync("src/features/contrasts/comparison.css", "utf8");
  document.head.append(style);
  const node = document.createElement("div");
  node.className = "cmp";
  document.body.append(node);
  const canvas = vi
    .spyOn(HTMLCanvasElement.prototype, "getContext")
    .mockReturnValue(null);
  const chart = init(node, undefined, {
    renderer: "svg",
    width: 500,
    height: 200,
  });
  try {
    chart.setOption({
      animation: false,
      tooltip: { ...chartTooltip, trigger: "axis" },
      xAxis: { type: "value" },
      yAxis: { type: "value" },
      series: [
        {
          name: "Validation",
          type: "line",
          data: [
            [1, 0.35],
            [2, 0.3],
          ],
        },
      ],
    });
    chart.dispatchAction({ type: "showTip", seriesIndex: 0, dataIndex: 0 });
    chart.getZr().flush();
    expect(node.querySelector('[fill="var(--panel)"]')).toBeTruthy();
    const text = [...node.querySelectorAll('text[fill="var(--text)"]')].map(
      (t) => t.textContent,
    );
    expect(text).toContain("Validation");
    expect(text).toContain("0.35");
    for (const [theme, panel, ink] of [
      ["dark", "#191c1f", "#f2f4f5"],
      ["light", "#fff", "#171a1d"],
    ] as const) {
      document.documentElement.dataset.theme = theme;
      const css = getComputedStyle(document.documentElement);
      expect(css.getPropertyValue("--panel").trim()).toBe(panel);
      expect(css.getPropertyValue("--text").trim()).toBe(ink);
    }
  } finally {
    chart.dispose();
    canvas.mockRestore();
    delete document.documentElement.dataset.theme;
    style.remove();
    node.remove();
  }
});
