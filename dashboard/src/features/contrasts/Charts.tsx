import { useState, useRef, useEffect } from "react";
import { init, use } from "echarts/core";
import { LineChart, ScatterChart } from "echarts/charts";
import { GridComponent, TooltipComponent } from "echarts/components";
import { SVGRenderer } from "echarts/renderers";
import { chartTooltip } from "../../charts/tooltip";
import { labels, axes, type Axis, type Rows } from "./contrast";
use([LineChart, ScatterChart, GridComponent, TooltipComponent, SVGRenderer]);

/** Stable color for each run, even after switching reference. */
export function color(id: string) {
  return (
    "hsl(" +
    [...id].reduce((a, c) => (31 * a + c.charCodeAt(0)) % 360, 0) +
    ",65%,50%)"
  );
}

/** Keep validation observations discrete and use only measured coordinates. */
export function Charts({ rows }: { rows: Rows }) {
  const [x, setX] = useState<Axis>("seconds"),
    [y, setY] = useState<Axis>("reward");
  const scatter = useRef<HTMLDivElement>(null),
    loss = useRef<HTMLDivElement>(null);
  const compatible =
    !!rows[0]?.objective &&
    rows.every((r) => r.objective === rows[0]?.objective);
  const measured = rows.filter(
    (r) => r.metrics?.[x] != null && r.metrics?.[y] != null,
  );
  const hasLoss = compatible && rows.some((r) => r.series?.length);
  useEffect(() => {
    const charts: ReturnType<typeof init>[] = [];
    function plot(
      el: HTMLDivElement | null,
      a: string,
      b: string,
      series: unknown[],
    ) {
      if (!el) return;
      const chart = init(el, undefined, { renderer: "svg" });
      charts.push(chart);
      chart.setOption({
        animation: false,
        tooltip: { ...chartTooltip },
        grid: { left: 65, right: 24, bottom: 52 },
        xAxis: { type: "value", name: a, nameLocation: "center", nameGap: 30 },
        yAxis: { type: "value", name: b },
        series,
      });
    }
    plot(
      scatter.current,
      labels[x],
      labels[y],
      measured.map((r) => ({
        name: r.id.slice(0, 8),
        color: color(r.id),
        type: "scatter",
        symbolSize: 12,
        data: [[r.metrics?.[x], r.metrics?.[y]]],
      })),
    );
    plot(
      loss.current,
      "Optimizer step",
      "Loss",
      rows.flatMap((r) =>
        (["loss", "eval_loss"] as const).map((k) => ({
          type: k === "loss" ? "line" : "scatter",
          symbol: k === "loss" ? "circle" : "diamond",
          color: color(r.id),
          name: r.id.slice(0, 8) + " " + k,
          data:
            r.series?.filter((p) => p[k] != null).map((p) => [p.step, p[k]]) ??
            [],
        })),
      ),
    );
    if (!charts.length) return;
    const observer = new ResizeObserver(() =>
      charts.forEach((c) => c.resize()),
    );
    for (const c of charts) observer.observe(c.getDom());
    return () => {
      observer.disconnect();
      charts.forEach((c) => c.dispose());
    };
  }, [rows, x, y, hasLoss]);
  return (
    <>
      <div className="grid">
        {[x, y].map((v, i) => (
          <label key={i}>
            {i ? "Y" : "X"} axis
            <select
              value={v}
              onChange={(e) => (i ? setY : setX)(e.target.value as Axis)}
            >
              {axes.map((a) => (
                <option key={a} value={a}>
                  {labels[a]}
                </option>
              ))}
            </select>
          </label>
        ))}
      </div>
      <p>
        {rows.length - measured.length} omitted for missing measurements.
        Descriptive only.
      </p>
      {!!measured.length && <div ref={scatter} style={{ height: 270 }} />}
      {hasLoss ? (
        <>
          <p>Training lines · validation diamonds</p>
          <div ref={loss} style={{ height: 270 }} />
        </>
      ) : (
        <p>No shared loss objective or measured losses.</p>
      )}
    </>
  );
}
