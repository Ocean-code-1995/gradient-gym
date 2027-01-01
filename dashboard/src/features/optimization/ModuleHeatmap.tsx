import { ParameterUpdates, hasUpdate } from "./ParameterUpdates";
import { DistributionInspector } from "./DistributionInspector";
import { SpectrumActivity, type Overlay } from "./SpectrumActivity";
import { useEffect, useState } from "react";
import { useQueries } from "@tanstack/react-query";
import { api, rootID } from "../../api/client";
import { response, metrics, readings, type Metric } from "./frames";
import { GradientContribution } from "./GradientContribution";
export type Arm = {
  base?: unknown;
  training?: unknown;
  id?: string | undefined;
  label: string;
  active?: boolean;
};
export function ModuleHeatmap({
  arms,
  spectrum,
}: {
  arms: Arm[];
  spectrum?: Overlay | undefined;
}) {
  const results = useQueries({
    queries: arms.map((a) => ({
      queryKey: ["optimization", rootID, a.id],
      queryFn: () => api("jobs/" + a.id + "/optimization", response),
      enabled: !!a.id,
      refetchInterval: a.active ? 5000 : (false as const),
    })),
  });
  const [role, setRole] = useState(0),
    [cursor, seek] = useState<number>(),
    [playing, play] = useState(false);
  const [metric, setMetric] = useState<Metric>("rms"),
    [view, setView] = useState("Activity"),
    [filter, search] = useState(""),
    [focus, select] = useState("");
  const result = results[role],
    data = result?.data,
    frames = data?.frames.filter((f) => f.step > 0) ?? [],
    summary = data?.frames.find((f) => !f.step);
  const index =
      cursor == null ? frames.length - 1 : Math.min(cursor, frames.length - 1),
    current = frames[index];
  useEffect(() => {
    if (!playing) return;
    if (index >= frames.length - 1) {
      play(false);
      return;
    }
    const timer = setTimeout(() => seek(index + 1), 900);
    return () => clearTimeout(timer);
  }, [playing, index, frames.length]);
  const base = arms[0]?.base as
    { revision?: string; name?: string } | undefined;
  const peerBase = arms[1]?.base as typeof base;
  const match =
    base?.name &&
    base.name === peerBase?.name &&
    base.revision?.match(/^[a-f0-9]{40}$/) &&
    base.revision === peerBase?.revision;
  const tabs =
    arms.length > 1 &&
    arms.map((a, i) => (
      <button
        key={i}
        aria-pressed={i === role}
        onClick={() => {
          play(false);
          setRole(i);
          setView("Activity");
          search("");
          select("");
          seek(undefined);
        }}
      >
        {a.label}
      </button>
    ));
  const analysis = spectrum && (
    <SpectrumActivity
      data={spectrum}
      inspect={(name) => {
        play(false);
        setRole(spectrum.role);
        setMetric("rms");
        search(name);
        select(name);
        setView("Evolution");
      }}
    />
  );
  if (!current)
    return (
      <div>
        {tabs}
        {analysis}
        <p>
          {result?.isError
            ? "Diagnostics unavailable"
            : result?.isFetching
              ? "Loading observations…"
              : "No recorded module captures"}
        </p>
      </div>
    );
  const available = metrics.filter((k) =>
    frames.some((f) => f.rows.some((r) => r[k] != null)),
  );
  const key = available.includes(metric) ? metric : (available[0] ?? metric);
  const maps = frames.map((f) => readings(f, key)),
    values = maps[index]!;
  const max = maps.reduce(
    (m, map) => Math.max(m, ...Array.from(map.values(), (v) => v ?? 0)),
    0,
  );
  const rows = current.rows.filter((r) => r.name.includes(filter));
  const updates = frames.some((f) => f.rows.some(hasUpdate));
  const distributions = frames.some((f) =>
    f.rows.some((r) => r.histogram || r.percentiles),
  );
  const evolution = view === "Evolution";
  const total = current.total,
    n = current.interval,
    planned =
      Math.floor(total / n) +
      Number(n > 1) +
      Number(total > 1 && total % n !== 0);
  return (
    <div>
      <h3>Module diagnostics · pre-clip gradients and applied steps</h3>
      {tabs}
      {analysis}
      <details>
        <summary>
          {frames.length} / {planned} captures · every {n} updates
        </summary>
        Host collection{" "}
        {summary ? summary.elapsed.toFixed(3) + " s" : "unavailable"} · Dropped
        or skipped {summary?.dropped ?? "unknown"} · {data?.bytes} JSON bytes ·
        Slowdown unavailable without paired benchmark
      </details>
      {[
        ...(updates ? ["Parameter updates"] : []),
        ...(available.length ? ["Activity", "Evolution"] : []),
        ...(frames.some((f) => f.rows.some((r) => r.histogram || r.percentiles))
          ? ["Distributions"]
          : []),
        ...(available.includes("contribution") ? ["Contribution"] : []),
      ].map((v) => (
        <button
          key={v}
          aria-pressed={view === v}
          onClick={() => {
            play(false);
            setView(v);
            if (v === "Contribution") setMetric("contribution");
          }}
        >
          {v}
        </button>
      ))}
      <div>
        <button
          onClick={() => {
            if (index === frames.length - 1) seek(0);
            play(!playing);
          }}
        >
          {playing ? "Pause" : "Play"}
        </button>
        <input
          type="range"
          aria-label="Recorded update"
          min={0}
          max={frames.length - 1}
          value={index}
          onChange={(e) => {
            play(false);
            seek(+e.target.value);
          }}
        />
        Step {current.step}
      </div>
      {updates &&
      (view === "Parameter updates" ||
        (!available.length && (!distributions || view !== "Distributions"))) ? (
        <ParameterUpdates
          frames={frames}
          current={current}
          focus={focus}
          select={select}
          role={role}
        />
      ) : view === "Distributions" || !available.length ? (
        <DistributionInspector
          frames={frames}
          current={current}
          focus={focus}
          select={select}
          pause={() => play(false)}
          labels={
            match
              ? [arms[role]!.label, arms[1 - role]!.label]
              : [arms[role]!.label]
          }
          other={
            match
              ? results[1 - role]?.data?.frames.find(
                  (f) => f.step === current.step,
                )
              : undefined
          }
        />
      ) : view === "Contribution" ? (
        <GradientContribution
          values={values}
          focus={(name) => {
            select(name);
            search(name);
            play(false);
            setView("Evolution");
          }}
        />
      ) : (
        <>
          <select
            aria-label="Module metric"
            value={key}
            onChange={(e) => setMetric(e.target.value as Metric)}
          >
            {available.map((k) => (
              <option key={k}>{k}</option>
            ))}
          </select>{" "}
          · 0 → {max.toPrecision(4)} · per-run scale
          <input
            placeholder="Filter tensor names"
            aria-label="Filter tensor names"
            value={filter}
            onChange={(e) => {
              search(e.target.value);
              play(false);
            }}
          />
          <div style={{ overflow: "auto", maxHeight: 390 }}>
            <table>
              <thead>
                <tr>
                  <th>Tensor · shape</th>
                  {(evolution ? frames : [current]).map((f) => (
                    <th key={f.step}>{f.step}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.name}>
                    <th>
                      <button
                        aria-pressed={focus === r.name}
                        onClick={() => {
                          select(r.name);
                          play(false);
                        }}
                      >
                        {r.name} · {r.shape.join("×")}
                      </button>
                    </th>
                    {(evolution ? maps : [values]).map((map, j) => {
                      const v = map.get(r.name);
                      return (
                        <td
                          key={j}
                          style={{
                            background:
                              v == null
                                ? "transparent"
                                : "rgba(38,188,149," +
                                  (0.07 + 0.55 * Math.sqrt(v / (max || 1))) +
                                  ")",
                          }}
                        >
                          <button
                            onClick={() => {
                              select(r.name);
                              play(false);
                              if (evolution) seek(j);
                            }}
                            title={String(v ?? "Unavailable")}
                          >
                            {v?.toPrecision(4) ?? (evolution ? "—" : r.status)}
                          </button>
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
