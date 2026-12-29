import { useQuery } from "@tanstack/react-query";
import { z } from "zod";
import { api, type jobs } from "../api/client";
export function Datasets({
  choose,
  cloud,
}: {
  choose: (dataset: string) => void;
  cloud: boolean;
}) {
  const files = useQuery({
    queryKey: ["datasets"],
    queryFn: () => api("datasets", z.array(z.string())),
  });
  return (
    <section>
      <h2>MBPP teacher traces</h2>
      <p>
        Local JSONL paths are relative to data/. Select a source to configure a
        run, then inspect its contents before launch.
      </p>
      {files.isLoading && <p role="status">Loading datasets…</p>}
      {files.error && (
        <p role="alert">
          {files.error.message}
          <button onClick={() => void files.refetch()}>Retry</button>
        </p>
      )}
      {files.data?.map((name) => (
        <p key={name}>
          {name}{" "}
          {cloud && name.endsWith(".jsonl") ? (
            "Local only · switch provider in builder"
          ) : (
            <button onClick={() => choose(name)}>Select dataset</button>
          )}
        </p>
      ))}
    </section>
  );
}
export function Overview({
  live,
  rows,
  open,
}: {
  live: boolean;
  rows: z.infer<typeof jobs>;
  open: (id: string) => void;
}) {
  const active = rows.filter(
    (r) =>
      !["succeeded", "failed", "cancelled", "interrupted"].includes(r.status),
  );
  return (
    <section>
      <h2>{active.length} active runs</h2>
      {!live && (
        <>
          <button onClick={() => open("experiments")}>
            Runs and saved drafts
          </button>{" "}
          <button onClick={() => open("compare")}>Compare results</button>
          <h3>Latest activity</h3>
        </>
      )}
      {(live ? active : rows.slice(0, 8)).map((r) => (
        <p key={r.id}>
          <button onClick={() => open(r.id)}>
            {r.label} · {r.id.slice(0, 8)}
          </button>{" "}
          {r.name} · {r.stage} · {r.created}
        </p>
      ))}
    </section>
  );
}
