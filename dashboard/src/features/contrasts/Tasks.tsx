import { useRef, useState } from "react";
import { names } from "../evaluation/FailureBreakdown";
import { pct, pp, type Report } from "../evaluation/evidenceSchema";
import { Switch } from "./ComparisonTabs";
import type { ViewProps, Pair } from "./comparison";

type Task = Report["tasks"][number];
export function grouped(tasks: Task[]) {
  const groups = new Map<string, Task[]>();
  for (const t of tasks) {
    const key = t.base + ":" + t.sft;
    const list = groups.get(key) ?? [];
    list.push(t);
    groups.set(key, list);
  }
  return [...groups.values()];
}
function Scatter({
  tasks,
  choose,
}: {
  tasks: Task[];
  choose: (list: Task[]) => void;
}) {
  return (
    <>
      <h3>Task scores · C ↑ vs R →</h3>
      <svg
        className="cmp-illustration"
        viewBox="0 0 320 310"
        style={{ maxHeight: 340, width: "100%" }}
        aria-label="Task score pairs. Above the diagonal favors candidate"
      >
        <path
          d="M32 20 V280 H292 M32 280 L292 20"
          fill="none"
          stroke="currentColor"
          opacity=".5"
        />
        <text x="10" y="22">
          1
        </text>
        <text x="18" y="291">
          0
        </text>
        <text x="290" y="300">
          1
        </text>
        {grouped(tasks).map((list, i) => {
          const t = list[0];
          if (!t) return null;
          const title =
            list.length + " tasks · " + pct(t.base) + " → " + pct(t.sft);
          return (
            <g
              key={i}
              transform={
                "translate(" +
                (32 + 260 * t.base) +
                "," +
                (280 - 260 * t.sft) +
                ")"
              }
              role="button"
              aria-label={title}
              tabIndex={0}
              onClick={() => choose(list)}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault();
                  choose(list);
                }
              }}
            >
              <title>{title}</title>
              <circle
                r={Math.min(24, 4 * Math.sqrt(list.length))}
                fill={
                  t.gain > 0
                    ? "var(--mint)"
                    : t.gain < 0
                      ? "#ed6868"
                      : "var(--sub)"
                }
                opacity=".73"
              />
              {list.length > 1 && (
                <text y="3" textAnchor="middle" fontSize="10">
                  {list.length}
                </text>
              )}
            </g>
          );
        })}
      </svg>
      <p>Above diagonal: candidate better · counts show coincident tasks.</p>
    </>
  );
}
function Bars({
  title,
  values,
  max,
  rate,
  choose,
}: {
  title: string;
  values: (number | null)[];
  max: number;
  rate: boolean;
  choose?: (i: number) => void;
}) {
  return (
    <div className="cmp-bars">
      <b>{title}</b>
      {values.map((v, i) => (
        <button
          key={i}
          disabled={!choose || v == null}
          onClick={() => choose?.(i)}
          className={i ? "cand" : "ref"}
        >
          {i ? "C" : "R"}
          <i style={{ width: (100 * (v ?? 0)) / max + "%" }} />
          {v == null ? "—" : rate ? pct(v / max) : v + "/" + max}
        </button>
      ))}
    </div>
  );
}
type Outcome = keyof typeof names;
const keys = Object.keys(names) as Outcome[];
export function Tasks({
  data,
  options: o,
  set,
  r,
  diagnostics,
}: ViewProps & { r: Report; diagnostics: boolean; token: string }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [selected, inspect] = useState<Pair[]>([]);
  const rows = data.pairs ?? [],
    matrix = data.matrix;
  const key = diagnostics ? "outcomes" : "scores",
    rate = o[key] === "Rates";
  function show(list: Pair[]) {
    inspect(list);
    dialog.current?.showModal();
  }
  function subset(list: Task[]) {
    const ids = new Set(list.map((t) => t.task_id));
    show(rows.filter((p) => ids.has(p.task)));
  }
  if (!matrix || !rows.length)
    return (
      <section>
        Aggregate evidence only. No individual task scores or diagnostics.
      </section>
    );
  const solved = new Map<number, number[]>();
  for (const p of rows) {
    const previous = solved.get(p.task) ?? [0, 0];
    solved.set(
      p.task,
      [p.r, p.c].map(
        (a, i) => (previous[i] ?? 0) + Number(a.passed === p.total),
      ),
    );
  }
  const complete = rows.every((p) => p.r.outcome && p.c.outcome);
  const both = (p: Pair) => p.r.passed < p.total && p.c.passed < p.total;
  const filters = ["All", "Improvements", "Regressions", "Both failed"];
  const list = rows.filter((p) =>
    o.filter === "Improvements"
      ? p.c.passed > p.r.passed
      : o.filter === "Regressions"
        ? p.r.passed > p.c.passed
        : o.filter === "Both failed"
          ? both(p)
          : true,
  );
  const freq = Array.from({ length: r.attempts + 1 }, (_, i) => i);
  const active = keys.filter((k) =>
    rows.some((p) => p.r.outcome === k || p.c.outcome === k),
  );
  return (
    <section>
      <header>
        <h2>{diagnostics ? "Failure diagnostics" : "Benchmark performance"}</h2>
        <Switch
          label="Display"
          items={["Counts", "Rates"]}
          value={rate ? "Rates" : "Counts"}
          change={(x) => set(key, x)}
        />
      </header>
      {!diagnostics ? (
        <>
          <Bars
            title="Mean fraction of tests passed"
            values={[r.base, r.sft]}
            max={1}
            rate
          />
          <Bars
            title="Fully correct attempts"
            values={["r", "c"].map(
              (_, i) =>
                rows.filter((p) => (i ? p.c : p.r).passed === p.total).length,
            )}
            max={rows.length}
            rate={rate}
          />
          <Bars
            title={"Solved at least once in " + r.attempts + " attempts"}
            values={[matrix[0] + matrix[1], matrix[0] + matrix[2]]}
            max={r.tasks.length}
            rate={rate}
          />
          <div className="cmp-cols">
            <div>
              <Switch
                items={["Task scores", "Success frequency"]}
                label="Task view"
                value={o.tasks ?? "Task scores"}
                change={(x) => set("tasks", x)}
              />
              {o.tasks === "Success frequency" ? (
                freq.map((k) => (
                  <Bars
                    key={k}
                    title={k + " successful attempts"}
                    max={r.tasks.length}
                    rate={rate}
                    values={[0, 1].map(
                      (i) =>
                        [...solved.values()].filter((v) => v[i] === k).length,
                    )}
                    choose={(i) =>
                      show(rows.filter((p) => solved.get(p.task)?.[i] === k))
                    }
                  />
                ))
              ) : (
                <Scatter tasks={r.tasks} choose={subset} />
              )}
            </div>
            <div>
              <h3>Tasks solved at least once</h3>
              <table>
                <thead>
                  <tr>
                    <th>R ↓ / C →</th>
                    <th>Yes</th>
                    <th>No</th>
                  </tr>
                </thead>
                <tbody>
                  {[0, 1].map((i) => (
                    <tr key={i}>
                      <th>{i ? "No" : "Yes"}</th>
                      {[0, 1].map((j) => (
                        <td key={j}>
                          <button
                            onClick={() =>
                              show(
                                rows.filter((p) => {
                                  const pair = solved.get(p.task);
                                  return (
                                    Number(!pair?.[0]) === i &&
                                    Number(!pair?.[1]) === j
                                  );
                                }),
                              )
                            }
                          >
                            {matrix[2 * i + j]}
                          </button>
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
              {["Improved", "Tied", "Regressed"].map((name, i) => (
                <button
                  key={name}
                  onClick={() =>
                    subset(r.tasks.filter((t) => Math.sign(t.gain) === 1 - i))
                  }
                >
                  {[r.better, r.tied, r.worse][i]} {name}
                </button>
              ))}
              <button
                onClick={() =>
                  subset([...r.tasks].sort((a, b) => b.gain - a.gain))
                }
              >
                Inspect all tasks
              </button>
            </div>
          </div>
        </>
      ) : (
        <>
          {!active.length ? (
            <p>
              Outcome diagnostics were not recorded. Test counts remain
              available.
            </p>
          ) : (
            <details open>
              <summary>Measured outcomes · select a bar to inspect</summary>
              {keys.map((k) => (
                <Bars
                  key={k}
                  title={names[k]}
                  max={rows.length}
                  rate={rate}
                  values={["r", "c"].map((_, i) =>
                    rows.every((p) => (i ? p.c : p.r).outcome != null)
                      ? rows.filter((p) => (i ? p.c : p.r).outcome === k).length
                      : null,
                  )}
                  choose={(i) =>
                    show(rows.filter((p) => (i ? p.c : p.r).outcome === k))
                  }
                />
              ))}
            </details>
          )}
          {complete ? (
            <>
              <h3>
                Outcome transitions · {rate ? "row percentages" : "attempts"}
              </h3>
              <div className="cmp-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>R ↓ / C →</th>
                      {active.map((k) => (
                        <th key={k}>{names[k]}</th>
                      ))}
                      <th>Total</th>
                    </tr>
                  </thead>
                  <tbody>
                    {active.map((a) => {
                      const group = rows.filter((p) => p.r.outcome === a);
                      return (
                        <tr key={a}>
                          <th>{names[a]}</th>
                          {active.map((b) => {
                            const hits = group.filter((p) => p.c.outcome === b);
                            return (
                              <td key={b}>
                                <button
                                  disabled={!hits.length}
                                  onClick={() => show(hits)}
                                >
                                  {rate
                                    ? group.length
                                      ? pct(hits.length / group.length)
                                      : "—"
                                    : hits.length}
                                </button>
                              </td>
                            );
                          })}
                          <td>{group.length}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                  <tfoot>
                    <tr>
                      <th>Total</th>
                      {active.map((k) => (
                        <td key={k}>
                          {rows.filter((p) => p.c.outcome === k).length}
                        </td>
                      ))}
                      <td>{rows.length}</td>
                    </tr>
                  </tfoot>
                </table>
              </div>
            </>
          ) : (
            <p>
              Incomplete diagnostics · transitions unavailable. Missing outcomes
              are not zero.
            </p>
          )}
          <Switch
            label="Attempt filter"
            items={filters}
            value={o.filter ?? "All"}
            change={(x) => set("filter", x)}
          />
          <button onClick={() => show(list)}>
            Inspect {list.length} attempts
          </button>
          <p>
            Attempt comparisons use tests passed. Both failed can overlap
            improvements or regressions.
          </p>
          {data.retained && (
            <a href={"#" + r.evaluation_id}>
              Manage private previews in original evaluation order
            </a>
          )}
        </>
      )}
      <dialog ref={dialog} className="cmp-drawer">
        <button onClick={() => dialog.current?.close()}>Close</button>
        <h2>Paired attempts · {selected.length}</h2>
        <p>Reference → Candidate · filtering does not change statistics.</p>
        <Switch
          label="Sort attempts"
          items={["Task", "Largest gain", "Largest regression"]}
          value={o.sort ?? "Task"}
          change={(x) => set("sort", x)}
        />
        {selected
          .slice()
          .sort((a, b) =>
            o.sort === "Largest gain" || o.sort === "Largest regression"
              ? ((a.c.passed - a.r.passed) / a.total -
                  (b.c.passed - b.r.passed) / b.total) *
                (o.sort === "Largest gain" ? -1 : 1)
              : a.task - b.task || a.attempt - b.attempt,
          )
          .map((p) => (
            <div key={p.task + ":" + p.attempt}>
              <b>
                Task {p.task} · Attempt {p.attempt + 1}
              </b>{" "}
              · {pp((100 * (p.c.passed - p.r.passed)) / p.total)}
              <p>
                {[p.r, p.c]
                  .map(
                    (a) =>
                      a.passed +
                      "/" +
                      p.total +
                      " · " +
                      (a.outcome ? names[a.outcome] : "No diagnostic") +
                      " " +
                      (a.phase ?? ""),
                  )
                  .join(" → ")}
              </p>
            </div>
          ))}
      </dialog>
    </section>
  );
}
