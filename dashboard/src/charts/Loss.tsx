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
import type { Run } from "../api/client";
use([
  LineChart,
  ScatterChart,
  GridComponent,
  TooltipComponent,
  DataZoomComponent,
  SVGRenderer,
  ToolboxComponent,
]);
export function Loss({
  events,
  theme,
}: {
  events: Run["events"];
  theme: string;
}) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const chart = init(el, undefined, { renderer: "svg" });
    const css = getComputedStyle(el);
    const color = (key: string) => css.getPropertyValue("--" + key).trim();
    const points = (key: "loss" | "eval_loss") =>
      events.filter((e) => e[key] != null).map((e) => [e.step, e[key]]);
    chart.setOption({
      animation: false,
      grid: { left: 48, right: 26, top: 36, bottom: 44 },
      textStyle: { color: color("sub") },
      tooltip: { trigger: "axis", renderMode: "richText" },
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
          data: points("loss"),
        },
        {
          name: "Validation",
          type: "line",
          lineStyle: { type: "dashed", width: 1.5 },
          symbol: "diamond",
          symbolSize: 12,
          itemStyle: { color: color("val") },
          data: points("eval_loss"),
        },
      ],
    });
    const resize = new ResizeObserver(() => chart.resize());
    resize.observe(el);
    return () => {
      resize.disconnect();
      chart.dispose();
    };
  }, [events, theme]);
  return (
    <div
      ref={ref}
      style={{ height: 270, overflow: "hidden", width: "100%" }}
      role="img"
      aria-label="Training loss and measured validation points by step. Values in event history."
    />
  );
}
