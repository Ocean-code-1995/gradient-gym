import { useEffect, useRef } from "react";
import { init, use } from "echarts/core";
import { LineChart, ScatterChart } from "echarts/charts";
import {
  GridComponent,
  TooltipComponent,
  DataZoomComponent,
  ToolboxComponent,
} from "echarts/components";
import { SVGRenderer } from "echarts/renderers";
import type { lossSeries } from "./lossSeries";
import { chartTooltip } from "./tooltip";
use([
  LineChart,
  ScatterChart,
  GridComponent,
  TooltipComponent,
  DataZoomComponent,
  SVGRenderer,
  ToolboxComponent,
]);
/**
 * Update measured series in place. Theme changes and unmount dispose the SVG
 * chart and disconnect its resize observer.
 */
export function Loss({
  points,
  theme,
}: {
  points: ReturnType<typeof lossSeries>;
  theme: string;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const instance = useRef<ReturnType<typeof init> | null>(null);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const chart = init(el, undefined, { renderer: "svg" });
    const css = getComputedStyle(el);
    const color = (key: string) => css.getPropertyValue("--" + key).trim();
    instance.current = chart;
    chart.setOption({
      animation: false,
      grid: { left: 48, right: 26, top: 36, bottom: 44 },
      textStyle: { color: color("sub") },
      tooltip: { ...chartTooltip, trigger: "axis" },
      toolbox: { feature: { saveAsImage: { type: "svg" }, restore: {} } },
      dataZoom: [{ type: "inside" }],
      xAxis: {
        type: "value",
        minInterval: 1,
        name: "Step",
        nameLocation: "center",
        nameGap: 26,
        splitLine: { show: false },
      },
      yAxis: {
        type: "value",
        scale: true,
        splitLine: { lineStyle: { color: color("edge") } },
      },
      series: [
        {
          name: "Train",
          type: "line",
          showSymbol: true,
          symbolSize: 5,
          itemStyle: { color: color("mint") },
          data: [],
        },
        {
          name: "Validation",
          type: "line",
          lineStyle: { type: "dashed", width: 1.5 },
          symbol: "diamond",
          symbolSize: 12,
          itemStyle: { color: color("val") },
          data: [],
        },
      ],
    });
    const resize = new ResizeObserver(() => chart.resize());
    resize.observe(el);
    return () => {
      resize.disconnect();
      instance.current = null;
      chart.dispose();
    };
  }, [theme]);
  useEffect(() => {
    instance.current?.setOption({
      series: [{ data: points.train }, { data: points.validation }],
    });
  }, [points, theme]);
  return (
    <div
      ref={ref}
      style={{ height: 270, overflow: "hidden", width: "100%" }}
      role="img"
      aria-label="Training loss and measured validation points by step. Values in event history."
    />
  );
}
