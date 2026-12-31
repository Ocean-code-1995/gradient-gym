import { useState, useEffect } from "react";
import { useQuery } from "@tanstack/react-query";
import { z } from "zod";
import { api, rootID } from "../../api/client";

export const names = {
  passed: "All tests passed",
  incorrect: "Incorrect tests",
  syntax: "Syntax error",
  runtime: "Runtime exception",
  memory_limit: "Memory limit exceeded",
  timeout: "Timeout",
  format: "Format failure",
  unknown: "Unknown",
};
const outcome = z.enum([
  "passed",
  "incorrect",
  "syntax",
  "runtime",
  "memory_limit",
  "timeout",
  "format",
  "unknown",
]);
export const attempt = z.object({
  index: z.number(),
  role: z.enum(["base", "sft"]),
  task_id: z.number(),
  attempt: z.number(),
  phase: z.string(),
  passed: z.number(),
  total: z.number(),
  outcome,
});
type Attempt = z.infer<typeof attempt>;
const summary = z.object({
  available: z.boolean(),
  rows: z.array(attempt).optional(),
  retained: z.boolean().optional(),
  expires: z.number().optional(),
});
const preview = z.object({
  text: z.string(),
  truncated: z.boolean(),
  expires: z.number(),
});

type Props = {
  id: string;
  token: string;
  reference: string;
  candidate: string;
};
/** Show measured attempt counts without putting private text into the query cache. */
export function FailureBreakdown({ id, token, reference, candidate }: Props) {
  const url = "benchmark/" + id + "/diagnostics/";
  const { data, error, refetch } = useQuery({
    queryKey: [rootID, id, "diagnostics"],
    queryFn: () => api(url + "summary", summary, {}, token),
    retry: false,
  });
  const [filter, select] = useState("");
  const [shown, show] = useState<{
    index: number;
    text: string;
    truncated: boolean;
    expires: number;
  }>();
  const [message, warn] = useState("");
  const [busy, setBusy] = useState(false);
  const [expired, expire] = useState(false);
  const expires = data?.expires;
  useEffect(() => {
    if (!expires) return;
    const clock = setTimeout(
      () => {
        expire(true);
        show(undefined);
      },
      Math.max(0, expires * 1000 - Date.now()),
    );
    return () => clearTimeout(clock);
  }, [expires]);
  async function inspect(index?: number) {
    if (
      index === undefined &&
      !window.confirm(
        "Permanently delete all local previews for this evaluation?",
      )
    )
      return;
    setBusy(true);
    warn("");
    show(undefined);
    try {
      if (index === undefined) {
        await api(url + "delete", summary, {}, token);
        expire(true);
        void refetch();
      } else {
        const result = await api(
          url + "reveal?index=" + index,
          preview,
          {},
          token,
        );
        if (result.expires * 1000 > Date.now()) show({ ...result, index });
      }
    } catch {
      warn("Preview unavailable. Check expiry and local permissions.");
    } finally {
      setBusy(false);
    }
  }
  if (!data?.available || !data.rows)
    return (
      <p>
        {error
          ? "Could not verify attempt diagnostics."
          : data
            ? "Attempt diagnostics unavailable for this evaluation."
            : "Checking attempt diagnostics…"}
      </p>
    );
  const rows = data.rows;
  const pairs = new Map<string, Attempt[]>();
  for (const row of rows) {
    const key = row.task_id + ":" + row.attempt;
    const group = pairs.get(key) ?? [];
    group.push(row);
    pairs.set(key, group);
  }
  function counts(role: Attempt["role"], value: string) {
    const roleRows = rows.filter((r) => r.role === role);
    return roleRows.length
      ? roleRows.filter((r) => r.outcome === value).length +
          " / " +
          roleRows.length
      : "Unavailable";
  }
  const visible = Array.from(pairs.entries()).filter(
    ([, pair]) => !filter || pair.some((r) => r.outcome === filter),
  );
  const canRead = !!expires && !expired;
  return (
    <section>
      <h2>Attempt outcomes</h2>
      <p>
        Counts per generated answer, not task scores. Reused references have no
        new diagnostics.
      </p>
      <div style={{ overflowX: "auto" }}>
        <table>
          <thead>
            <tr>
              <th>Outcome</th>
              <th>Reference · {reference}</th>
              <th>Candidate · {candidate}</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(names).map(([key, label]) => (
              <tr key={key}>
                <th scope="row">{label}</th>
                <td>{counts("base", key)}</td>
                <td>{counts("sft", key)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {canRead ? (
        <p>
          Private previews expire {new Date(expires * 1000).toUTCString()}{" "}
          <button disabled={busy} onClick={() => void inspect()}>
            Delete previews…
          </button>
        </p>
      ) : (
        <p>
          {data.retained
            ? "Previews expired or deleted."
            : "Answer previews not retained."}
        </p>
      )}
      {message && <p role="alert">{message}</p>}
      <label>
        Filter pairs by either outcome
        <select
          value={filter}
          onChange={(e) => {
            select(e.target.value);
            show(undefined);
          }}
        >
          <option value="">All outcomes</option>
          {Object.entries(names).map(([key, label]) => (
            <option value={key} key={key}>
              {label}
            </option>
          ))}
        </select>
      </label>
      {!visible.length && <p>No matching attempts.</p>}
      {visible.map(([key, pair]) => (
        <details key={key}>
          <summary>
            Task {pair[0]!.task_id} · Attempt {pair[0]!.attempt + 1} ·{" "}
            {pair.map((r) => r.passed + "/" + r.total).join(" → ")}
          </summary>
          {pair.map((r) => (
            <div key={r.role}>
              <p>
                {r.role === "base" ? "Reference" : "Candidate"} ·{" "}
                {names[r.outcome]} · {r.phase} · {r.passed}/{r.total} tests
              </p>
              {canRead &&
                (shown?.index === r.index ? (
                  <>
                    <button onClick={() => show(undefined)}>
                      Hide preview
                    </button>
                    <pre
                      style={{
                        whiteSpace: "pre-wrap",
                        overflowWrap: "anywhere",
                      }}
                    >
                      {shown.text}
                    </pre>
                    {shown.truncated && "Truncated at 4 KiB"}
                  </>
                ) : (
                  <button disabled={busy} onClick={() => void inspect(r.index)}>
                    Reveal {r.role === "base" ? "reference" : "candidate"} plain
                    text
                  </button>
                ))}
            </div>
          ))}
        </details>
      ))}
    </section>
  );
}
