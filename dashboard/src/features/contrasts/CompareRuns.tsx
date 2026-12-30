import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import type { z } from "zod";
import { jobs, api, rootID } from "../../api/client";
import { Charts, color } from "./Charts";
import { axes, labels, report, flatten } from "./contrast";

/** Select explicit run IDs independently of the historical paired report. */
export function CompareRuns({
  rows,
  token,
}: {
  rows: z.infer<typeof jobs>;
  token: string;
}) {
  const [ids, set] = useState<string[]>([]),
    [show, toggle] = useState(false),
    [active, start] = useState(false);
  const [minimum, setMinimum] = useState("1");
  const result = useQuery({
    queryKey: ["contrast", rootID, ...ids],
    queryFn: () => api("contrasts", report, { ids }, token),
    enabled: active && ids.length > 1,
    retry: false,
  });
  const data = active ? result.data : undefined;
  const title = (id: string) => {
    const row = rows.find((r) => r.id === id);
    return (
      (row?.comparison?.candidate ?? row?.model_label ?? row?.label ?? "Run") +
      " · " +
      id.slice(0, 8)
    );
  };
  const configs = data?.rows.map((r) => flatten(r.config ?? {})) ?? [];
  const keys = [...new Set(configs.flatMap((c) => Object.keys(c)))].filter(
    (k) => show || new Set(configs.map((c) => c[k])).size > 1,
  );
  return (
    <section>
      <details open={location.hash === "#compare" || undefined}>
        <summary>Compare runs · {ids.length} selected</summary>
        <p>
          Choose one entry per training run. Select its evaluation for quality
          metrics.
        </p>
        <div style={{ maxHeight: 200, overflow: "auto" }}>
          {rows
            .filter((r) => r.action !== "probe")
            .map((r) => (
              <label key={r.id} style={{ display: "block" }}>
                <input
                  type="checkbox"
                  style={{ width: "auto" }}
                  checked={ids.includes(r.id)}
                  disabled={ids.length >= 32 && !ids.includes(r.id)}
                  onChange={(e) => {
                    start(false);
                    set(
                      e.target.checked
                        ? [...ids, r.id]
                        : ids.filter((id) => id !== r.id),
                    );
                  }}
                />{" "}
                {title(r.id)} · {r.action} · {r.status}
              </label>
            ))}
        </div>
        <label>
          Reference
          <select
            value={ids[0] ?? ""}
            onChange={(e) =>
              set([
                e.target.value,
                ...ids.filter((id) => id !== e.target.value),
              ])
            }
          >
            {ids.map((id) => (
              <option value={id} key={id}>
                {title(id)}
              </option>
            ))}
          </select>
        </label>
        <button
          disabled={ids.length < 2 || result.isFetching}
          onClick={() => start(true)}
        >
          Compare saved runs
        </button>
        {result.isFetching && <p>Verifying evidence…</p>}
        {active && result.error && <p role="alert">{result.error.message}</p>}
        {data && !result.isFetching && !result.error && (
          <>
            <p>
              Exploratory · candidate minus reference. 95% paired task intervals
              do not measure training-seed variation. HF estimates use rounded
              runtime, not invoices. Quick runs test the workflow only. Dashes
              mean missing or not applicable.
            </p>
            <label>
              Minimum gain worth adopting (pp)
              <input
                type="number"
                min="0"
                step="0.1"
                value={minimum}
                onChange={(e) => setMinimum(e.target.value)}
              />
            </label>
            <div style={{ overflowX: "auto" }}>
              <table>
                <thead>
                  <tr>
                    <th>Metric</th>
                    {data.rows.map((r) => (
                      <th key={r.id}>
                        <span style={{ color: color(r.id) }}>● </span>
                        {r.strategy && <strong>{r.strategy} · </strong>}
                        {title(r.id)}{" "}
                        {r.id === data.reference ? "(reference)" : ""}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {axes.map((a) => (
                    <tr key={a}>
                      <th>{labels[a]}</th>
                      {data.rows.map((r) => (
                        <td key={r.id}>
                          {r.metrics?.[a]?.toLocaleString(undefined, {
                            maximumFractionDigits: 5,
                          }) ?? "—"}
                        </td>
                      ))}
                    </tr>
                  ))}
                  <tr>
                    <th>Gain [95% CI] · pp</th>
                    {data.rows.map(({ id, reason, paired: p }) => (
                      <td key={id}>
                        {p ? (
                          <>
                            {p.gain_pp.toFixed(2)} [
                            {p.interval_pp.map((n) => n.toFixed(2)).join(", ")}]
                            · {p.verdict}
                            <p>
                              {p.better} better / {p.worse} worse / {p.tied}{" "}
                              tied
                            </p>
                            {minimum !== "" &&
                              Number(minimum) >= 0 &&
                              (p.interval_pp[0] >= Number(minimum)
                                ? "Interval meets minimum"
                                : "Minimum not established")}
                          </>
                        ) : (
                          reason
                        )}
                      </td>
                    ))}
                  </tr>
                </tbody>
              </table>
            </div>
            <Charts rows={data.rows} />
            <h3>Configuration differences</h3>
            <button onClick={() => toggle(!show)}>
              {show ? "Hide" : "Show"} unchanged
            </button>
            <div style={{ overflowX: "auto" }}>
              <table>
                <thead>
                  <tr>
                    <th>Setting</th>
                    {data.rows.map((r) => (
                      <th key={r.id}>{title(r.id)}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {keys.map((k) => (
                    <tr key={k}>
                      <th>{k}</th>
                      {configs.map((c, i) => (
                        <td
                          key={i}
                          style={{ maxWidth: 340, overflowWrap: "anywhere" }}
                        >
                          {c[k] ?? "—"}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <a
              download="contrast.json"
              href={
                "data:application/json;charset=utf-8," +
                encodeURIComponent(JSON.stringify(data))
              }
            >
              Save comparison and provenance
            </a>
          </>
        )}
      </details>
    </section>
  );
}
