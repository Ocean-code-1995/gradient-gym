import { useEffect, useRef } from "react";
import { init, use, connect, disconnect } from "echarts/core";
import { LineChart } from "echarts/charts";
import {
  DataZoomComponent,
  GridComponent,
  TooltipComponent,
} from "echarts/components";
import { SVGRenderer } from "echarts/renderers";
import { colors } from "./comparison";
import { chartTooltip } from "../../charts/tooltip";
use([
  LineChart,
  DataZoomComponent,
  GridComponent,
  TooltipComponent,
  SVGRenderer,
]);
export type Trace = {
  name: string;
  role: number;
  validation?: boolean;
  points: [number, number | null][];
};
/** Use the same series for keyboard inspection and plots. Nulls break telemetry lines. */
export function Plot({
  traces,
  x,
  y,
  group,
  mini = false,
  log = false,
}: {
  traces: Trace[];
  x: string;
  y: string;
  group?: string;
  mini?: boolean;
  log?: boolean;
}) {
  const node = useRef<HTMLDivElement>(null);
  const signature = JSON.stringify(traces);
  const present = traces.filter((t) => t.points.some((p) => p[1] != null));
  useEffect(() => {
    if (!node.current || !present.length || !node.current.clientWidth) return;
    const chart = init(node.current, undefined, { renderer: "svg" });
    if (group) {
      chart.group = group;
      connect(group);
    }
    chart.setOption({
      animation: false,
      textStyle: { fontSize: 12 },
      grid: { left: 57, right: 22, top: 24, bottom: mini ? 32 : 78 },
      tooltip: { ...chartTooltip, trigger: "axis" },
      dataZoom: mini
        ? []
        : [
            { type: "inside", zoomOnMouseWheel: "ctrl" },
            { type: "slider", height: 16, bottom: 10 },
          ],
      xAxis: {
        type: "value",
        name: x,
        axisLabel: { color: "#8896aa" },
        nameTextStyle: { color: "#8896aa" },
        nameLocation: "middle",
        nameGap: 26,
      },
      yAxis: {
        type: log ? "log" : "value",
        scale: true,
        name: y,
        axisLabel: { color: "#8896aa" },
        nameTextStyle: { color: "#8896aa" },
        splitLine: { lineStyle: { opacity: 0.18 } },
      },
      series: present.map((t) => ({
        name: t.name,
        type: "line",
        data: t.points,
        color: colors[t.role],
        symbol: t.validation ? "diamond" : t.role ? "triangle" : "circle",
        symbolSize: t.validation ? 8 : 4,
        showSymbol: t.validation || t.points.length < 30,
        lineStyle: { type: t.validation ? "dashed" : "solid" },
      })),
    });
    const resize = new ResizeObserver(() => chart.resize());
    resize.observe(node.current);
    return () => {
      resize.disconnect();
      chart.dispose();
      if (group) disconnect(group);
    };
  }, [signature, x, y, group, mini, log]);
  if (!present.length) return <p>No recorded {y} measurements.</p>;
  return (
    <>
      <div
        ref={node}
        style={{ height: mini ? 155 : 310 }}
        aria-label={y + " by " + x}
      />
      {!mini && (
        <details>
          <summary>Measured values · {y}</summary>
          <div className="cmp-scroll">
            <table>
              <thead>
                <tr>
                  <th>Series</th>
                  <th>{x}</th>
                  <th>{y}</th>
                </tr>
              </thead>
              <tbody>
                {present.map((t) =>
                  t.points.map(([a, b], i) => (
                    <tr key={t.name + i}>
                      <td>{t.name}</td>
                      <td>{a}</td>
                      <td>{b ?? "—"}</td>
                    </tr>
                  )),
                )}
              </tbody>
            </table>
          </div>
        </details>
      )}
    </>
  );
}
