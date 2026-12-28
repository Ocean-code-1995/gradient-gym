import { useState } from "react";
import type { Run } from "../../api/client";
import { InfoHint } from "../../ui/InfoHint";
import {
  category,
  columns,
  describe,
  groupSteps,
  type Metric,
  type Group,
} from "./timeline";
type Entries = Run["events"];
function raw(rows: Entries) {
  return <pre>{JSON.stringify(rows, null, 2)}</pre>;
}
function Metrics({ groups }: { groups: Group[] }) {
  const [order, set] = useState<{ key: Metric; dir: number }>({
    key: "step",
    dir: 1,
  });
  const [limit, more] = useState(50);
  const sorted = [...groups].sort((a, b) => {
    const x = a.values[order.key],
      y = b.values[order.key];
    return x == null ? Number(y != null) : y == null ? -1 : (x - y) * order.dir;
  });
  return (
    <div style={{ overflowX: "auto" }}>
      <table>
        <thead>
          <tr>
            {columns.map((k, i) => (
              <th
                key={k}
                aria-sort={
                  order.key !== k
                    ? "none"
                    : order.dir === 1
                      ? "ascending"
                      : "descending"
                }
              >
                <button
                  onClick={() =>
                    set({ key: k, dir: order.key === k ? -order.dir : 1 })
                  }
                >
                  {
                    ["Step", "Loss", "Validation", "LR", "Grad norm", "Epoch"][
                      i
                    ]
                  }
                </button>
              </th>
            ))}
            <th>Details</th>
          </tr>
        </thead>
        <tbody>
          {sorted.slice(0, limit).map((g) => (
            <tr key={g.key}>
              {columns.map((k) => {
                const v = g.values[k];
                return (
                  <td key={k}>
                    <code>
                      {v == null
                        ? "—"
                        : k === "step"
                          ? v
                          : k === "learning_rate"
                            ? v.toExponential(2)
                            : v.toFixed(4)}
                    </code>
                  </td>
                );
              })}
              <td>
                <details>
                  <summary>
                    {g.entries.map((e) => "#" + e.id).join(", ")}
                  </summary>
                  {raw(g.entries)}
                </details>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {limit < groups.length && (
        <button onClick={() => more(limit + 50)}>Show more steps</button>
      )}
    </div>
  );
}

/** Inspect committed observations without duplicating private storage controls. */
export function RunTimeline({ events }: { events: Entries }) {
  const [view, show] = useState("Timeline"),
    [filter, choose] = useState("all"),
    [query, search] = useState("");
  const rows = events.filter(
    (e) =>
      (filter === "all" ||
        category(e) === filter ||
        e.severity === filter ||
        (filter === "error" && e.error != null)) &&
      (describe(e) + " " + JSON.stringify(e))
        .toLowerCase()
        .includes(query.trim().toLowerCase()),
  );
  const progress = rows.filter((e) => e.stage === "course_progress");
  const groups = groupSteps(rows);
  const ids = new Set(groups.flatMap((g) => g.entries.map((e) => e.id)));
  const errors = events.filter((e) => e.error || e.severity === "error");
  return (
    <section className="timeline">
      <header>
        <h2>
          Run Timeline <InfoHint topic="timeline" /> · {events.length} events
        </h2>
        <div>
          {["Timeline", "Metrics", "Raw JSON"].map((v) => (
            <button
              key={v}
              className={v === view ? "selected" : ""}
              aria-pressed={v === view}
              onClick={() => show(v)}
            >
              {v}
            </button>
          ))}
        </div>
      </header>
      {errors.length > 0 && (
        <p role="alert">
          {errors.length} error(s) · {errors.map(describe).join(", ")}
        </p>
      )}
      <header>
        <input
          aria-label="Search events"
          placeholder="Search events…"
          type="search"
          value={query}
          onChange={(e) => search(e.target.value)}
        />
        <select
          aria-label="Filter events"
          value={filter}
          onChange={(e) => choose(e.target.value)}
        >
          {[
            "all",
            "setup",
            "training",
            "validation",
            "evaluation",
            "artifacts",
            "warning",
            "error",
          ].map((s) => (
            <option key={s}>{s}</option>
          ))}
        </select>
      </header>
      {!rows.length ? (
        <p>No matching events</p>
      ) : view === "Raw JSON" ? (
        raw(rows)
      ) : view === "Metrics" ? (
        groups.length ? (
          <Metrics groups={groups} />
        ) : (
          <p>No step measurements</p>
        )
      ) : (
        rows.map((e) => {
          if (e.stage === "course_progress")
            return e.id === progress[0]?.id ? (
              <details key={e.id}>
                <summary>Evaluation · {progress.length} observations</summary>
                {progress.map((p) => (
                  <details key={p.id}>
                    <summary>{describe(p)}</summary>
                    {raw([p])}
                  </details>
                ))}
              </details>
            ) : null;
          if (ids.has(e.id))
            return e.id === groups[0]?.entries[0]?.id ? (
              <details key={e.id}>
                <summary>Training · {groups.length} measured steps</summary>
                <Metrics groups={groups} />
              </details>
            ) : null;
          const at = e.observed_at ?? e.time;
          return (
            <details key={e.id}>
              <summary>
                <code>
                  {at && Number.isFinite(Date.parse(at))
                    ? new Date(at).toISOString().slice(11, 19) + " UTC"
                    : "#" + e.id}
                </code>{" "}
                ·{" "}
                {e.severity && e.severity !== "info" ? e.severity + " · " : ""}
                {describe(e)}
                {e.duration_s != null && " · " + e.duration_s.toFixed(2) + " s"}
              </summary>
              {raw([e])}
            </details>
          );
        })
      )}
    </section>
  );
}
