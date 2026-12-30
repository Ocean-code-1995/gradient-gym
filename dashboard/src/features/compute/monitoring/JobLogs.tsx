import { useEffect, useRef, useState } from "react";
import { z } from "zod";
import { useQuery } from "@tanstack/react-query";
import { runKey } from "../../runs/useRun";
import { api } from "../../../api/client";

export const snapshot = z.object({
  truncated: z.boolean(),
  unavailable: z.boolean(),
  entries: z
    .array(
      z.object({
        time: z.number().nullish(),
        level: z.enum(["info", "warning", "error"]),
        message: z.string().max(256),
      }),
    )
    .max(500),
});
type Snapshot = z.infer<typeof snapshot>;

/** Display only server-projected text. Finished attempts get one read on expansion. */
export function JobLogs({
  id,
  active,
  token,
  live,
  error,
  retry,
}: {
  id: string;
  active: boolean;
  token: string;
  live: Snapshot | undefined;
  error: boolean;
  retry: () => void;
}) {
  const archive = useQuery({
    queryKey: ["diagnostics", ...runKey(id)],
    enabled: !active,
    retry: false,
    gcTime: 0,
    staleTime: Infinity,
    queryFn: () => api("jobs/" + id + "/diagnostics", snapshot, {}, token),
  });
  const data = active ? live : (archive.data ?? live);
  const [level, filter] = useState("all");
  const [search, find] = useState("");
  const [follow, scroll] = useState(true);
  const [feedback, say] = useState("");
  const box = useRef<HTMLPreElement>(null);
  const lines =
    data?.entries
      .filter(
        (e) =>
          (level === "all" || level === e.level) &&
          e.message.toLowerCase().includes(search.trim().toLowerCase()),
      )
      .map((e) =>
        [
          e.time == null ? "—" : new Date(e.time * 1000).toISOString(),
          e.level.toUpperCase(),
          e.message,
        ].join("  "),
      )
      .join("\n") ?? "";
  useEffect(() => {
    const node = box.current;
    if (node && follow) node.scrollTop = node.scrollHeight;
  }, [lines, follow]);
  function download() {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([lines], { type: "text/plain" }));
    a.download = "training-logs.txt";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
  const unavailable = data?.unavailable || (active ? error : archive.isError);
  return (
    <>
      <div className="run-values">
        <select
          aria-label="Severity"
          value={level}
          onChange={(e) => filter(e.target.value)}
        >
          <option value="all">All</option>
          <option value="info">Info</option>
          <option value="warning">Warnings</option>
          <option value="error">Errors</option>
        </select>
        <input
          type="search"
          aria-label="Search messages"
          placeholder="Search messages"
          value={search}
          onChange={(e) => find(e.target.value)}
        />
      </div>
      {unavailable ? (
        <p role="alert">
          Log refresh interrupted.{" "}
          <button onClick={() => (active ? retry() : void archive.refetch())}>
            Retry
          </button>
        </p>
      ) : (
        <p>
          {!data ? "Loading…" : active ? "Live · UTC" : "Final snapshot · UTC"}
          {data?.truncated && " · older messages omitted"}
        </p>
      )}
      <pre
        ref={box}
        className="job-tail"
        tabIndex={0}
        onScroll={(e) => {
          const n = e.currentTarget;
          if (n.scrollTop + n.clientHeight < n.scrollHeight - 4) scroll(false);
        }}
      >
        {lines ||
          (data?.entries.length
            ? "No matches"
            : data
              ? "No safe messages yet"
              : "")}
      </pre>
      <label>
        <input
          type="checkbox"
          checked={follow}
          onChange={(e) => scroll(e.target.checked)}
        />{" "}
        Auto-scroll
      </label>
      {!follow && <button onClick={() => scroll(true)}>Jump to latest</button>}
      <button
        disabled={!lines}
        onClick={async () => {
          try {
            await navigator.clipboard.writeText(lines);
            say("Copied");
          } catch {
            say("Clipboard unavailable");
          }
        }}
      >
        Copy logs
      </button>
      <button disabled={!lines} onClick={download}>
        Download .txt
      </button>
      <span role="status">{feedback}</span>
    </>
  );
}
