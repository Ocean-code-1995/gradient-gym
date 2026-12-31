import { useMutation, useQuery } from "@tanstack/react-query";
import { z } from "zod";
import { api, rootID } from "../../../api/client";
import { reviewMessage } from "../../compute/useJobReview";

const status = z.object({
  source: z.string(),
  state: z.enum([
    "unavailable",
    "restorable",
    "cached",
    "ready",
    "blocked",
    "expired",
    "discarded",
    "busy",
    "running",
    "succeeded",
    "scored",
  ]),
  attempt: z.string().nullish(),
  expires: z.number().optional(),
  reason: z.string().optional(),
  completed: z.number().int().nonnegative().optional(),
  total: z.number().int().positive().optional(),
  rescore: z.boolean().optional(),
  failure: z
    .object({
      role: z.enum(["base", "sft"]),
      task: z.number().int(),
      attempt: z.number().int().positive(),
      reason: z.string(),
    })
    .nullish(),
  cleanup: z.string().nullish(),
});
type Action = "status" | "check" | "retry" | "discard" | "restore";

/** Only a deliberate retry can start local scoring; never generate here. */
export function ScoringRecovery({
  id,
  token,
  open,
}: {
  id: string;
  token: string;
  open: (id: string) => void;
}) {
  const request = (action: Action) =>
    api("benchmark/" + id + "/scoring/" + action, status, {}, token);
  const query = useQuery({
    queryKey: ["scoring", rootID, id],
    queryFn: () => request("status"),
    retry: false,
    refetchInterval: (q) =>
      ["running", "busy"].includes(q.state.data?.state ?? "") ? 5000 : false,
  });
  const act = useMutation({
    mutationFn: request,
    onSuccess: (reply) => {
      if (reply.attempt && reply.attempt !== id) open(reply.attempt);
    },
  });
  const info = act.data ?? query.data;
  if (query.error && !info)
    return (
      <p role="alert">
        Could not check local scoring.{" "}
        <button onClick={() => void query.refetch()}>Refresh status</button>
      </p>
    );
  if (!info || (info.state === "unavailable" && info.source === id))
    return null;
  const cached = ["ready", "blocked", "cached"].includes(info.state);
  return (
    <section>
      {info.source !== id && (
        <button onClick={() => open(info.source)}>Original generation</button>
      )}
      {info.attempt !== id && (
        <>
          <h3>Local scoring · {info.state}</h3>
          <p role="status">
            {info.reason ??
              (cached
                ? "Generation complete. Resume locally without another GPU job."
                : "")}
          </p>
          {info.failure && (
            <p role="alert">
              {info.failure.role === "base" ? "Reference" : "Candidate"} · Task{" "}
              {info.failure.task} · Attempt {info.failure.attempt}:{" "}
              {info.failure.reason}. Check Docker before retrying.
            </p>
          )}
          {info.total !== undefined && (
            <p>
              {info.completed} / {info.total} answers saved ·{" "}
              {info.completed === info.total
                ? "Ready to finish analysis"
                : "Resume at answer " + ((info.completed ?? 0) + 1)}
            </p>
          )}
          {info.rescore && (
            <p>
              Updated memory-limit scoring applies to both models. Original
              answers are unchanged.
            </p>
          )}
          {info.cleanup && <p>Private staging: {info.cleanup}</p>}
          {info.attempt ? (
            <button onClick={() => open(info.attempt ?? id)}>
              Open scoring attempt
            </button>
          ) : (
            <>
              {info.expires && cached && (
                <p>
                  Private recovery expires{" "}
                  {new Date(info.expires * 1000).toLocaleString()}
                </p>
              )}
              <fieldset disabled={act.isPending}>
                {info.state === "restorable" && (
                  <button onClick={() => act.mutate("restore")}>
                    Restore from private receipt
                  </button>
                )}
                {(cached || info.state === "busy") && (
                  <button onClick={() => act.mutate("check")}>
                    Recheck Docker
                  </button>
                )}
                {cached && (
                  <>
                    <button
                      className="primary"
                      disabled={info.state !== "ready"}
                      onClick={() => act.mutate("retry")}
                    >
                      Retry scoring locally
                    </button>
                    <button
                      onClick={() => {
                        if (
                          window.confirm(
                            "Discard local recovery answers? This cannot be undone.",
                          )
                        )
                          act.mutate("discard");
                      }}
                    >
                      Discard recovery data…
                    </button>
                  </>
                )}
              </fieldset>
            </>
          )}
          {act.error && <p role="alert">{reviewMessage(act.error)}</p>}
        </>
      )}
    </section>
  );
}
