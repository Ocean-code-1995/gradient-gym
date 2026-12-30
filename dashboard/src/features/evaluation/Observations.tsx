import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { z } from "zod";
import { api, endpoint, rootID } from "../../api/client";
import { pct, pp, type Report } from "./evidenceSchema";

const page = z.object({
  task: z.int(),
  total: z.int().positive(),
  rows: z.array(
    z.object({
      attempt: z.int().nonnegative(),
      base: z.number().min(0).max(1),
      sft: z.number().min(0).max(1),
    }),
  ),
});

/** Request a fresh verified projection; never download a client-selected path. */
async function download(id: string, token: string): Promise<void> {
  const response = await fetch(endpoint("runs/" + id + "/observations"), {
    method: "POST",
    headers: { "X-GG": token },
  });
  if (
    !response.ok ||
    response.headers.get("content-type") !== "application/vnd.apache.parquet"
  )
    throw new Error("Export blocked. Verify the evaluation and refresh.");
  const url = URL.createObjectURL(await response.blob());
  const a = document.createElement("a");
  a.href = url;
  a.download = id + "-attempts.parquet";
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/** Read indexed attempts for the selected task without treating them as independent tasks. */
export function Observations({
  r,
  token,
  task,
}: {
  r: Report;
  token: string;
  task: number | null;
}) {
  const [offset, set] = useState(0);
  const id = r.evaluation_id;
  const request = useQuery({
    queryKey: ["attempts", rootID, id, task, offset],
    enabled: task !== null,
    retry: false,
    queryFn: async () => {
      const result = await api(
        "runs/" + id + "/observations?task=" + task + "&offset=" + offset,
        page,
        {},
        token,
      );
      if (result.task !== task || result.total !== r.attempts)
        throw new Error("Attempt mismatch. Verify this evaluation.");
      return result;
    },
  });
  const exportRows = useMutation({
    mutationFn: () => download(id, token),
    retry: false,
  });
  const count = r.tasks.length * r.attempts * 2;
  return (
    <div>
      <header>
        <b>
          Verified · {count} / {count} observations
        </b>
        <button
          disabled={exportRows.isPending || request.isError}
          onClick={() => exportRows.mutate()}
        >
          Export Parquet
        </button>
      </header>
      <p>
        Choose a task below to inspect attempts. Use Statistical settings to
        reanalyse offline.
      </p>
      {exportRows.error && <p role="alert">{exportRows.error.message}</p>}
      {request.error && <p role="alert">{request.error.message}</p>}
      {task !== null && request.isFetching && (
        <p role="status">Checking observations…</p>
      )}
      {request.data && !request.isError && !request.isFetching && (
        <div className="scroll" tabIndex={0}>
          <table aria-label="Generation attempts">
            <caption>
              Task {task} · aligned by index, not necessarily by seed
            </caption>
            <thead>
              <tr>
                <th>Attempt</th>
                <th>Reference</th>
                <th>Candidate</th>
                <th>Gain</th>
              </tr>
            </thead>
            <tbody>
              {request.data.rows.map((row) => (
                <tr key={row.attempt}>
                  <td>{row.attempt + 1}</td>
                  <td>{pct(row.base)}</td>
                  <td>{pct(row.sft)}</td>
                  <td>{pp(100 * (row.sft - row.base))}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {request.data.total > 25 && (
            <header>
              <button disabled={!offset} onClick={() => set(offset - 25)}>
                Previous
              </button>
              <button
                disabled={offset + 25 >= request.data.total}
                onClick={() => set(offset + 25)}
              >
                Next
              </button>
            </header>
          )}
        </div>
      )}
    </div>
  );
}
