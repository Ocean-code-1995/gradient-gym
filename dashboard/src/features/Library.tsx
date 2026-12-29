import { useState, useRef, useEffect, type ReactNode } from "react";
import { useQuery, useMutation } from "@tanstack/react-query";
import { z } from "zod";
import { api, rootID } from "../api/client";
const model = z.object({
  name: z.string(),
  revision: z.string(),
  size: z.number(),
  managed: z.boolean(),
  hidden: z.boolean(),
});
export type ModelRef = Pick<z.infer<typeof model>, "name" | "revision">;
const response = z.object({
  name: z.string().optional(),
  revision: z.string().optional(),
  size: z.number().optional(),
  free: z.number().optional(),
  confirmation: z.string().optional(),
  references: z.array(z.string()).optional(),
  status: z.string().optional(),
});
const bytes = (n: number) => (n / 1e9).toFixed(3) + " GB";
function ReviewDialog({
  children,
  cancel,
}: {
  children: ReactNode;
  cancel: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const node = ref.current;
    if (!node?.showModal) return;
    node.showModal();
    node.querySelector("button")?.focus();
    return () => node.close();
  }, []);
  return (
    <dialog aria-label="Review model changes" ref={ref} onCancel={cancel}>
      {children}
    </dialog>
  );
}
export function Library({
  token,
  choose,
}: {
  token: string;
  choose: (m: ModelRef, scan: boolean) => void;
}) {
  const list = useQuery({
    queryKey: ["library", rootID],
    queryFn: () => api("models", model.array()),
  });
  const [name, set] = useState("Qwen/Qwen3-1.7B"),
    [revision, pin] = useState("main"),
    [query, search] = useState(""),
    [hidden, show] = useState(false);
  const action = useMutation({
    mutationFn: ({
      m,
      op,
      confirmation = "",
    }: {
      m: ModelRef;
      op: string;
      confirmation?: string;
    }) =>
      api(
        "models",
        response,
        { name: m.name, revision: m.revision, action: op, confirmation },
        token,
      ),
    onSettled: () => void list.refetch(),
  });
  const data = action.data,
    vars = action.variables;
  return (
    <section>
      <h2>Model library</h2>
      <fieldset disabled={action.isPending}>
        <div className="grid">
          <label>
            Public Hub model
            <input
              value={name}
              onChange={(e) => {
                set(e.target.value);
                action.reset();
              }}
            />
          </label>
          <label>
            Revision
            <input
              value={revision}
              onChange={(e) => {
                pin(e.target.value);
                action.reset();
              }}
            />
          </label>
        </div>
        <button
          onClick={() =>
            action.mutate({ m: { name, revision }, op: "inspect" })
          }
        >
          Inspect model
        </button>
        {data?.confirmation && vars && (
          <ReviewDialog cancel={() => action.reset()}>
            <h3>
              {vars.op === "preview"
                ? "Delete local weights?"
                : "Download pinned model?"}
            </h3>
            <p>
              {vars.m.name} · {data.revision ?? vars.m.revision}
            </p>
            <p>
              {vars.op === "preview" ? "Estimated reclaimable" : "Download"} ·{" "}
              {bytes(data.size ?? 0)}{" "}
              {data.free != null && " · Free " + bytes(data.free)}
            </p>
            {data.references && (
              <>
                <p>
                  {data.references.length} references · History, masks and
                  analysis stay available. Local use requires re-download.
                </p>
                <details>
                  <summary>View dependencies</summary>
                  {data.references.map((r) => (
                    <p key={r}>{r}</p>
                  ))}
                </details>
              </>
            )}
            <button onClick={() => action.reset()}>Cancel</button>
            <button
              onClick={() =>
                action.mutate({
                  m: { ...vars.m, revision: data.revision ?? vars.m.revision },
                  op: vars.op === "preview" ? "delete" : "download",
                  confirmation: data.confirmation ?? "",
                })
              }
            >
              {vars.op === "preview"
                ? "Delete local weights"
                : "Download model"}
            </button>
          </ReviewDialog>
        )}
        <p role="status">
          {action.isPending ? "Working…" : data?.status}{" "}
          {data?.status &&
            data.size != null &&
            bytes(data.size) + " observed free space change"}
        </p>
        {(list.error || action.error) && (
          <p role="alert">{(list.error || action.error)?.message}</p>
        )}
        <label>
          Search models
          <input value={query} onChange={(e) => search(e.target.value)} />
        </label>
        <label>
          <input
            type="checkbox"
            checked={hidden}
            onChange={(e) => show(e.target.checked)}
          />{" "}
          Show removed
        </label>
        {list.data
          ?.filter(
            (m) =>
              (!m.hidden || hidden) &&
              m.name.toLowerCase().includes(query.toLowerCase()),
          )
          .map((m) => (
            <section key={m.name + m.revision}>
              <h3>{m.name}</h3>
              <p>
                {m.revision} · {bytes(m.size)} ·{" "}
                {m.managed ? "Managed" : "Shared HF cache · read only"}
              </p>
              {!m.hidden &&
                (["Qwen/Qwen3-1.7B", "Qwen/Qwen3-0.6B"].includes(m.name) ? (
                  <>
                    <button onClick={() => choose(m, true)}>
                      Analyze with Spectrum
                    </button>
                    <button onClick={() => choose(m, false)}>
                      Configure training
                    </button>
                  </>
                ) : (
                  <p>Unsupported for training and analysis</p>
                ))}
              <details>
                <summary>Manage storage</summary>
                <button
                  onClick={() => {
                    if (
                      m.hidden ||
                      confirm("Remove from library? Files stay on disk.")
                    )
                      action.mutate({ m, op: m.hidden ? "restore" : "hide" });
                  }}
                >
                  {m.hidden ? "Restore" : "Remove from library…"}
                </button>
                {m.managed && (
                  <button
                    onClick={() => {
                      action.mutate({ m, op: "preview" });
                      window.scrollTo(0, 0);
                    }}
                  >
                    Delete local weights…
                  </button>
                )}
              </details>
            </section>
          ))}
      </fieldset>
    </section>
  );
}
