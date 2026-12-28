import { useState, useEffect, useRef } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, rootID } from "../../api/client";
import { InfoHint } from "../../ui/InfoHint";
import { init, use } from "echarts/core";
import { LineChart } from "echarts/charts";
import {
  GridComponent,
  TooltipComponent,
  LegendComponent,
} from "echarts/components";
import { SVGRenderer } from "echarts/renderers";
import {
  readings,
  values,
  series,
  labels,
  gb,
  percent,
  type Samples,
} from "./resources";
use([GridComponent, TooltipComponent, LegendComponent, LineChart, SVGRenderer]);

function History({
  rows,
  device,
  theme,
}: {
  rows: Samples;
  device: string;
  theme: string;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const [hidden, toggle] = useState<string[]>([]);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const chart = init(el, undefined, { renderer: "svg" });
    const css = getComputedStyle(el);
    const light = css.colorScheme === "light";
    const data = series(rows, device);
    chart.setOption({
      animation: false,
      textStyle: { color: css.getPropertyValue("--sub") },
      grid: { left: 55, right: 22, top: 12, bottom: 35 },
      tooltip: {
        trigger: "axis",
        renderMode: "richText",
        valueFormatter: (v: number) => percent(v),
      },
      color: [
        light ? "#175FAD" : "#70B7FF",
        light ? "#915400" : "#F5B85B",
        css.getPropertyValue("--mint"),
        css.getPropertyValue("--val"),
      ],
      xAxis: { type: "time" },
      yAxis: {
        type: "value",
        min: 0,
        max: 100,
        axisLabel: { formatter: "{value}%" },
      },
      series: labels.map((name, i) => ({
        type: "line",
        name,
        showSymbol: rows.length < 15,
        lineStyle: { type: i % 2 ? "dashed" : "solid" },
        data: hidden.includes(name) ? [] : data.map((p) => [p[0], p[i + 1]]),
      })),
    });
    const observer = new ResizeObserver(() => chart.resize());
    observer.observe(el);
    return () => {
      observer.disconnect();
      chart.dispose();
    };
  }, [rows, device, theme, hidden]);
  return (
    <>
      <div ref={ref} style={{ height: 210 }} aria-hidden="true" />
      {labels.map((name) => (
        <button
          key={name}
          aria-pressed={!hidden.includes(name)}
          onClick={() =>
            toggle(
              hidden.includes(name)
                ? hidden.filter((n) => n !== name)
                : [...hidden, name],
            )
          }
        >
          {hidden.includes(name) ? "Show " : "Hide "}
          {name}
        </button>
      ))}
      <details>
        <summary>Measurements · newest first</summary>
        <div style={{ maxHeight: 300, overflow: "auto" }}>
          <table>
            <thead>
              <tr>
                <th>Time (UTC)</th>
                {labels.map((l) => (
                  <th key={l}>{l}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {[...rows].reverse().map((s) => (
                <tr key={s.at}>
                  <td>{new Date(s.at * 1000).toISOString().slice(11, 19)}</td>
                  {values(s, device).map((n, i) => (
                    <td key={i}>{percent(n)}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </>
  );
}

/** Poll local storage, never the provider. A stopped stream is not an idle GPU. */
export function HardwareResources({
  id,
  active,
  theme,
}: {
  id: string;
  active: boolean;
  theme: string;
}) {
  const [seconds, range] = useState(0),
    [host, selectHost] = useState(""),
    [gpu, selectGpu] = useState("");
  const q = useQuery({
    queryKey: ["resources", rootID, id, seconds, active],
    queryFn: () =>
      api("jobs/" + id + "/resources?seconds=" + seconds, readings),
    refetchInterval: active ? 5000 : false,
    retry: false,
  });
  const samples = q.data?.samples ?? [];
  const hosts = [...new Set(samples.map((s) => s.replica))];
  const replica = hosts.includes(host) ? host : (hosts[0] ?? "");
  const rows = samples.filter((s) => s.replica === replica);
  const last = rows.at(-1);
  const devices = [
    ...new Set(rows.flatMap((s) => s.gpus.map((g) => g.device))),
  ];
  const device = devices.includes(gpu) ? gpu : (devices[0] ?? "");
  const chip = last?.gpus.find((g) => g.device === device);
  const summary = q.data?.summary?.hosts[replica],
    stats = summary?.devices[device];
  const status = q.isError
    ? "Unavailable"
    : !last
      ? active
        ? "Waiting for samples"
        : "Not recorded"
      : !active
        ? "Recorded"
        : Date.now() / 1000 - last.at > 15
          ? "Stale"
          : "Live · 5s";
  return (
    <section>
      <header>
        <h2>
          Hardware Resources <InfoHint topic="resources" />
        </h2>
        <b>{status}</b>
      </header>
      {last && (
        <>
          <header>
            <select
              aria-label="Time window"
              value={seconds}
              onChange={(e) => range(Number(e.target.value))}
            >
              <option value={300}>5 min</option>
              <option value={900}>15 min</option>
              <option value={0}>Full run</option>
            </select>
            {hosts.length > 1 && (
              <select
                aria-label="Replica"
                value={replica}
                onChange={(e) => selectHost(e.target.value)}
              >
                {hosts.map((h) => (
                  <option key={h}>{h}</option>
                ))}
              </select>
            )}
            {devices.length > 1 && (
              <select
                aria-label="GPU"
                value={device}
                onChange={(e) => selectGpu(e.target.value)}
              >
                {devices.map((d) => (
                  <option key={d}>{d}</option>
                ))}
              </select>
            )}
          </header>
          <p>
            Last sample · {new Date(last.at * 1000).toLocaleString()}{" "}
            {q.data?.truncated && " · latest 10,000 only"}
          </p>
          <div className="metrics">
            {values(last, device).map((n, i) => (
              <div key={i}>
                {labels[i]}
                <strong>{percent(n)}</strong>
                {n != null && (
                  <meter aria-label={labels[i]} max={100} value={n} />
                )}
                <br />
                {i === 1 && gb(last.ram.used) + " / " + gb(last.ram.total)}
                {i === 3 && chip && gb(chip.used) + " / " + gb(chip.total)}
              </div>
            ))}
          </div>
          <History rows={rows} device={device} theme={theme} />
          {summary && (
            <p>
              Full run · {summary.count} samples ·{" "}
              {summary.covered_s.toFixed(1)}s observed ·{" "}
              {summary.gap_s.toFixed(1)}s missing · Mean CPU{" "}
              {percent(summary.mean_cpu)} · Peak RAM {gb(summary.peak_ram)}{" "}
              {stats && (
                <>
                  {" "}
                  · Mean GPU {percent(stats.mean_gpu)} · Idle{" "}
                  {stats.idle_s.toFixed(1)}s · Mean / peak VRAM{" "}
                  {gb(stats.mean_bytes)} / {gb(stats.peak_bytes)}
                </>
              )}
            </p>
          )}
        </>
      )}
    </section>
  );
}
