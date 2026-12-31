import { duplicateRun, type Draft } from "../experiments/drafts";
import { ScoringRecovery } from "../evaluation/workspace/ScoringRecovery";
import { BenchmarkProgress } from "../evaluation/workspace/BenchmarkProgress";
import { FailureBreakdown } from "../evaluation/FailureBreakdown";
import { Analysis } from "../evaluation/Analysis";
import { EvaluationProgress } from "../evaluation/EvaluationProgress";
import { HardwareResources } from "./HardwareResources";
import { Verify } from "../Storage";
import { Results } from "../Results";
import { RemoteRun } from "../compute/RemoteRun";
import { api, type Run, type jobs } from "../../api/client";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { z } from "zod";
import { runKey } from "./useRun";
import type { useExperimentSubmission } from "../experiments/useExperimentSubmission";

function RecoverWorker({ id, token }: { id: string; token: string }) {
  const client = useQueryClient();
  const recovery = useMutation({
    mutationFn: () =>
      api(
        "runs/" + id + "/recover",
        z.object({ status: z.string() }),
        {},
        token,
      ),
    onSuccess: () => client.invalidateQueries({ queryKey: runKey(id) }),
  });
  return (
    <>
      <button disabled={recovery.isPending} onClick={() => recovery.mutate()}>
        Recover stopped worker
      </button>
      {recovery.error && <p role="alert">{recovery.error.message}</p>}
    </>
  );
}
export function RunDetail({
  run,
  active,
  token,
  theme,
  open,
  rows,
  duplicate,
  check,
}: {
  run: Run;
  active: boolean;
  token: string;
  theme: string;
  open: (id: string) => void;
  rows: z.infer<typeof jobs>;
  duplicate?: (draft: Draft) => void;
  check: ReturnType<typeof useExperimentSubmission>["check"];
}) {
  const { id, source } = run;
  const copy = useMutation({
    mutationFn: () => duplicateRun(id, token),
    onSuccess: (d) => duplicate?.(d),
  });
  const trained =
    run.status === "succeeded" &&
    run.profile !== "smoke" &&
    (run.candidate || run.remote?.stage === "training");
  return (
    <>
      <section>
        <header>
          <span>
            {run.label} · {run.created.slice(0, 19)} UTC
          </span>
          {source && <button onClick={() => open(source)}>Source run</button>}
          {active && (!run.remote || run.remote.scoring) && (
            <RecoverWorker id={id} token={token} />
          )}
          <Verify key={id} id={id} />
        </header>
        {run.model_label && <h2>{run.model_label}</h2>}
        {run.comparison && (
          <>
            <h2>{run.comparison.protocol}</h2>
            <div className="grid">
              {(["reference", "candidate"] as const).map((role) => {
                const key =
                  run.comparison![
                    (role + "_id") as "reference_id" | "candidate_id"
                  ];
                return (
                  <div key={role}>
                    <p>{role === "reference" ? "Reference" : "Candidate"}</p>
                    <strong>{run.comparison![role]}</strong>
                    <p>{run.design?.[role].revision.slice(0, 12)}</p>
                    {key !== id && /^[a-f0-9]{32}$/.test(key) && (
                      <button onClick={() => open(key)}>
                        Training · {key.slice(0, 8)}
                      </button>
                    )}
                  </div>
                );
              })}
            </div>
            <p>
              Gain = candidate − reference.{" "}
              {run.design?.classification === "exploratory"
                ? "Different or unknown origins. Do not attribute this difference to fine-tuning alone."
                : ""}
            </p>
          </>
        )}
        {trained && (
          <>
            <header>
              <button
                className="primary"
                onClick={() => open("evaluation/" + id)}
              >
                Evaluate model →
              </button>
              {duplicate && (
                <button disabled={copy.isPending} onClick={() => copy.mutate()}>
                  Duplicate run
                </button>
              )}
            </header>
            {copy.error && <p role="alert">{copy.error.message}</p>}
            {!rows.some((r) => r.source === id && r.analysis_summary) && (
              <p>No completed evaluation as candidate yet.</p>
            )}
          </>
        )}
        {!run.design && (
          <p>
            Checkpoint:{" "}
            {run.remote?.revision
              ? "private Hub"
              : run.candidate
                ? "saved"
                : "not available"}{" "}
            · Prepared data: {run.prepared ? "saved" : "not available"}
          </p>
        )}
        {rows
          .filter(
            (x) =>
              x.id !== id &&
              (x.source === id ||
                x.comparison?.reference_id === id ||
                x.comparison?.candidate_id === id),
          )
          .map((x) => (
            <button key={x.id} onClick={() => open(x.id)}>
              {x.comparison?.protocol ?? x.action} · {x.status} ·{" "}
              {x.id.slice(0, 8)}
            </button>
          ))}
      </section>
      {run.remote && (
        <RemoteRun
          key={id}
          run={run}
          active={active}
          token={token}
          open={open}
        />
      )}
      {run.remote && (
        <HardwareResources key={id} id={id} active={active} theme={theme} />
      )}
      {run.design && !active && (
        <ScoringRecovery id={id} key={id} token={token} open={open} />
      )}
      {run.analysis_summary ? (
        <>
          <Analysis run={run} key={id} id={id} token={token} />
          {run.design && (
            <FailureBreakdown
              key={id}
              id={id}
              token={token}
              reference={run.design.reference.label}
              candidate={run.design.candidate.label}
            />
          )}
        </>
      ) : run.design ? (
        <BenchmarkProgress run={run} />
      ) : (
        run.remote?.stage === "evaluation" && (
          <EvaluationProgress
            events={run.events}
            remote={run.remote}
            id={id}
            status={run.status}
          />
        )
      )}
      <Results
        key={id}
        run={run}
        theme={theme}
        active={active}
        token={token}
        resume={() => void check("resume", run.recipe, run.profile, id)}
        retest={(fresh) =>
          void check(fresh ? "fresh" : "evaluate", run.recipe, run.profile, id)
        }
      />
    </>
  );
}
