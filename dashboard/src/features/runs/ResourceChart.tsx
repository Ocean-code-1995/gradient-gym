import { useEffect, useRef, useState } from "react";
import { init, use } from "echarts/core";
import { LineChart } from "echarts/charts";
import { GridComponent, TooltipComponent } from "echarts/components";
import { SVGRenderer } from "echarts/renderers";
import { gb, labels, percent, series, values, type Samples } from "./resources";
import "./resourceChart.css";
import { chartTooltip } from "../../charts/tooltip";

use([GridComponent, TooltipComponent, LineChart, SVGRenderer]);

/** Keep the plot and its accessible latest-value legend on one series order. */
export function ResourceChart({
  rows,
  device,
  theme,
}: {
  rows: Samples;
  device: string;
  theme: string;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const chart = useRef<ReturnType<typeof init> | null>(null);
  const [hidden, setHidden] = useState<string[]>([]);
  const [hover, point] = useState<string>();
  const [focus, select] = useState<string>();
  const target = hover ?? focus;
  const active = target && !hidden.includes(target) ? target : undefined;
  const last = rows.at(-1);
  const chip = last?.gpus.find((g) => g.device === device);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const instance = init(el, undefined, { renderer: "svg" });
    chart.current = instance;
    const observer = new ResizeObserver(() => instance.resize());
    observer.observe(el);
    return () => {
      observer.disconnect();
      instance.dispose();
      chart.current = null;
    };
  }, []);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const data = series(rows, device);
    function draw() {
      if (!el) return;
      const css = getComputedStyle(el);
      chart.current?.setOption(
        {
          animation: false,
          textStyle: { color: css.getPropertyValue("--sub") },
          grid: { left: 55, right: 22, top: 12, bottom: 35 },
          tooltip: {
            trigger: "axis",
            ...chartTooltip,
            valueFormatter: (v: number | null) => percent(v),
          },
          xAxis: { type: "time" },
          yAxis: {
            type: "value",
            min: 0,
            max: 100,
            axisLabel: { formatter: "{value}%" },
          },
          series: labels.flatMap((name, i) => {
            if (hidden.includes(name)) return [];
            const color = css.getPropertyValue("--resource-" + i).trim();
            const opacity = active && name !== active ? 0.2 : 1;
            return [
              {
                type: "line",
                name,
                id: name,
                showSymbol: rows.length < 15,
                color,
                itemStyle: { color, opacity },
                lineStyle: {
                  type: i % 2 ? "dashed" : "solid",
                  opacity,
                  width: name === active ? 3 : 2,
                },
                data: data.map((p) => [p[0], p[i + 1]]),
              },
            ];
          }),
        },
        { notMerge: true },
      );
    }
    const frame = requestAnimationFrame(draw);
    const media = window.matchMedia("(prefers-color-scheme: light)");
    if (theme === "system") media.addEventListener("change", draw);
    return () => {
      cancelAnimationFrame(frame);
      media.removeEventListener("change", draw);
    };
  }, [rows, device, theme, hidden, active]);

  return (
    <div className="resource-chart">
      <div className="metrics" role="group" aria-label="Toggle resource lines">
        {last &&
          values(last, device).map((n, i) => {
            const name = labels[i];
            if (!name) return null;
            const shown = !hidden.includes(name);
            return (
              <button
                type="button"
                key={name}
                aria-pressed={shown}
                style={{ color: "var(--resource-" + i + ")" }}
                onPointerEnter={() => point(name)}
                onPointerLeave={() => point(undefined)}
                onFocus={() => select(name)}
                onBlur={() => select(undefined)}
                onClick={() =>
                  setHidden((prev) =>
                    prev.includes(name)
                      ? prev.filter((x) => x !== name)
                      : [...prev, name],
                  )
                }
              >
                <span className="resource-key">{name}</span>
                <strong>{percent(n)}</strong>
                <span aria-hidden="true" className="resource-track">
                  {n != null && (
                    <span style={{ width: Math.min(n, 100) + "%" }} />
                  )}
                </span>
                <small>
                  {i === 1
                    ? gb(last.ram.used) + " / " + gb(last.ram.total)
                    : i === 3 && chip
                      ? gb(chip.used) + " / " + gb(chip.total)
                      : null}
                </small>
              </button>
            );
          })}
      </div>
      <div
        ref={ref}
        hidden={hidden.length === labels.length}
        style={{ height: 210 }}
        aria-hidden="true"
      />
      {hidden.length === labels.length && (
        <p role="status">All lines hidden. Select a metric above to show it.</p>
      )}
    </div>
  );
}
