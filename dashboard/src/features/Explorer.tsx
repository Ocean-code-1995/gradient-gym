import { CompareRuns } from "./contrasts/CompareRuns";
import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { z } from "zod";
import { api, jobs } from "../api/client";
import { InfoHint } from "../ui/InfoHint";
import { Verify } from "./Storage";
const analysis = z.object({
  path: z.string(),
  report: z.string(),
  results: z.array(
    z.object({
      name: z.string(),
      evaluation_id: z.string(),
      sft: z.number(),
      base: z.number(),
      gain_pp: z.number(),
      interval_pp: z.tuple([z.number(), z.number()]),
      verdict: z.string(),
    }),
  ),
});
type Rows = z.infer<typeof jobs>;
function parent(r: Rows[number]) {
  return ["evaluate", "fresh"].includes(r.action) ? r.source : r.id;
}
const pct = (x: number) => (100 * x).toFixed(2) + "%";
/**
 * Filter history by creation date (exclusive end) and request comparisons
 * from saved results for the selected IDs, without launching inference.
 */
export function Explorer({
  rows,
  token,
  open,
}: {
  rows: Rows;
  token: string;
  open: (id: string) => void;
}) {
  const [query, search] = useState("");
  const [from, start] = useState("");
  const [until, end] = useState("");
  const [status, setStatus] = useState("");
  const [method, setMethod] = useState("");
  const [ids, select] = useState<string[]>([]);
  const [draws, setDraws] = useState(5000);
  const chosen = rows.filter((r) => ids.includes(r.id));
  const first = chosen[0];
  const filtered = rows.filter(
    (r) =>
      [r.name, r.label, r.id, ...r.tags]
        .join(" ")
        .toLowerCase()
        .includes(query.toLowerCase()) &&
      (!status || r.status === status) &&
      (!method || r.method === method) &&
      (!from || r.created.slice(0, 10) >= from) &&
      (!until || r.created.slice(0, 10) < until),
  );
  const compare = useMutation({
    mutationFn: () => api("comparisons", analysis, { ids, draws }, token),
  });
  const result = compare.data;
  return (
    <>
      <CompareRuns rows={rows} token={token} />
      <section>
        <header>
          <h2>
            Filter runs <InfoHint topic="explorer" />
          </h2>
          <b>
            {filtered.length} of {rows.length}
          </b>
        </header>
        <div className="grid">
          <label>
            Search
            <input
              type="search"
              placeholder="Name, tag or ID"
              value={query}
              onChange={(e) => search(e.target.value)}
            />
          </label>
          <label>
            From · UTC
            <input
              type="date"
              value={from}
              onChange={(e) => start(e.target.value)}
            />
          </label>
          <label>
            Before · UTC
            <input
              type="date"
              value={until}
              onChange={(e) => end(e.target.value)}
            />
          </label>
          <label>
            Status
            <select value={status} onChange={(e) => setStatus(e.target.value)}>
              <option value="">All statuses</option>
              {[...new Set(rows.map((r) => r.status))].map((x) => (
                <option key={x}>{x}</option>
              ))}
            </select>
          </label>
          <label>
            Method
            <select value={method} onChange={(e) => setMethod(e.target.value)}>
              <option value="">All methods</option>
              {[...new Set(rows.map((r) => r.method))].map((x) => (
                <option key={x}>{x}</option>
              ))}
            </select>
          </label>
        </div>
        <header>
          <span>{chosen.length} selected · includes filtered rows</span>
          <div>
            <select
              aria-label="Bootstrap draws"
              value={draws}
              disabled={compare.isPending}
              onChange={(e) => {
                setDraws(Number(e.target.value));
                compare.reset();
              }}
            >
              <option value={5000}>5,000 draws</option>
              <option value={10000}>10,000 draws</option>
            </select>
            <button
              disabled={compare.isPending}
              onClick={() => {
                select([]);
                compare.reset();
              }}
            >
              Clear
            </button>
            <button
              className="primary"
              disabled={!chosen.length || compare.isPending}
              onClick={() => compare.mutate()}
            >
              {chosen.length === 1 ? "Reanalyze" : "Compare"} · {chosen.length}
            </button>
          </div>
        </header>
        {compare.error && <p role="alert">{compare.error.message}</p>}
        {!filtered.length && (
          <p>
            No matching runs. Change the filters or create a new experiment.
          </p>
        )}
        {[...new Set(filtered.map((r) => r.name))].map((name) => (
          <div key={name}>
            <h2>{name}</h2>
            <div className="scroll" tabIndex={0}>
              <table aria-label={name}>
                <thead>
                  <tr>
                    {[
                      "Run",
                      "Created · UTC",
                      "Method / device",
                      "Score",
                      "Train",
                      "Integrity",
                    ].map((h) => (
                      <th key={h}>{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {filtered
                    .filter((r) => r.name === name)
                    .map((r) => {
                      const checked = ids.includes(r.id);
                      const reason = !r.protocol
                        ? r.analysis_summary?.source === "aggregate"
                          ? "Aggregate only · open for analysis"
                          : "No paired result"
                        : first &&
                            (r.protocol !== first.protocol ||
                              first.name !== name)
                          ? "Different protocol or experiment"
                          : !checked &&
                              chosen.some((c) => parent(r) === parent(c))
                            ? "Run already selected"
                            : !checked && chosen.length >= 32
                              ? "Selection full"
                              : "";
                      return (
                        <tr key={r.id}>
                          <td>
                            <input
                              type="checkbox"
                              aria-label={"Select " + r.id}
                              checked={checked}
                              disabled={!!reason || compare.isPending}
                              onChange={() => {
                                select(
                                  checked
                                    ? ids.filter((x) => x !== r.id)
                                    : [...ids, r.id],
                                );
                                compare.reset();
                              }}
                            />
                            <button onClick={() => open(r.id)}>
                              {r.label} · {r.id.slice(0, 6)}
                            </button>
                            <div>
                              {r.profile} · {r.status}
                            </div>
                            {reason && <p>{reason}</p>}
                          </td>
                          <td>{r.created.slice(0, 19).replace("T", " ")}</td>
                          <td>
                            {r.method} · {r.device ?? "—"}
                          </td>
                          <td>
                            {r.score === null ? "—" : pct(r.score)}
                            {r.analysis_summary && (
                              <div>
                                {r.analysis_summary.source} · Δ{" "}
                                {r.analysis_summary.gain.toFixed(2)} pp{" "}
                                {r.analysis_summary.interval &&
                                  "[" +
                                    r.analysis_summary.interval
                                      .map((n) => n.toFixed(2))
                                      .join(", ") +
                                    "]"}
                              </div>
                            )}
                          </td>
                          <td>
                            {r.seconds === null
                              ? "—"
                              : r.seconds.toFixed(1) + "s"}
                          </td>
                          <td>
                            <Verify id={r.id} />
                          </td>
                        </tr>
                      );
                    })}
                </tbody>
              </table>
            </div>
          </div>
        ))}
      </section>
      {result && (
        <section>
          <header>
            <h2>Saved comparison · {first?.profile}</h2>
            <a
              download="comparison.md"
              href={
                "data:text/markdown;charset=utf-8," +
                encodeURIComponent(result.report)
              }
            >
              Export report
            </a>
          </header>
          <p>
            Paired task uncertainty against each run’s base ·{" "}
            {draws.toLocaleString()} draws. No between-run test. Local cost
            unavailable.
          </p>
          <div className="scroll" tabIndex={0}>
            <table>
              <thead>
                <tr>
                  <th>Evaluation</th>
                  <th>Base</th>
                  <th>SFT</th>
                  <th>Gain · 95% CI (pp)</th>
                  <th>Verdict</th>
                </tr>
              </thead>
              <tbody>
                {result.results.map((r) => (
                  <tr key={r.evaluation_id}>
                    <td>
                      {r.name} · {r.evaluation_id.slice(0, 6)}
                    </td>
                    <td>{pct(r.base)}</td>
                    <td>
                      {pct(r.sft)}
                      <meter
                        min={0}
                        max={1}
                        value={r.sft}
                        aria-label="SFT score"
                      />
                    </td>
                    <td>
                      {r.gain_pp.toFixed(2)} [
                      {r.interval_pp.map((x) => x.toFixed(2)).join(", ")}]
                    </td>
                    <td>{r.verdict}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <code>{result.path}</code>
        </section>
      )}
    </>
  );
}
