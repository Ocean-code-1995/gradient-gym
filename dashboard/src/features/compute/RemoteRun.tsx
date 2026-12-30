import { JobLogs } from "./monitoring/JobLogs";
import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { z } from "zod";
import { api, endpoint, type Run } from "../../api/client";
import { Compute } from "../Compute";
import { RunOverview } from "./monitoring/RunOverview";
import { useMonitor } from "./useMonitor";

type Props = { token: string; open: (id: string) => void };
function Checkpoint({
  run,
  token,
  toggle,
}: {
  run: Run;
  token: string;
  toggle: () => void;
}) {
  const remote = run.remote;
  const download = useMutation({
    mutationFn: () =>
      api(
        "jobs/" + run.id + "/download",
        z.object({ path: z.string() }),
        {},
        token,
      ),
  });

  const adapter = useMutation({
    mutationFn: () =>
      api(
        "jobs/" + run.id + "/download?adapter=true",
        z.object({ path: z.string() }),
        {},
        token,
      ),
  });
  if (!remote) return null;
  return (
    <>
      {remote.stage === "training" &&
        run.status === "succeeded" &&
        remote.revision && (
          <>
            <p>
              <a
                href={
                  "https://huggingface.co/" +
                  remote.repo +
                  "/tree/" +
                  remote.revision
                }
              >
                Verified private checkpoint ↗
              </a>{" "}
              · <code>{remote.revision}</code>
            </p>
            <button
              disabled={download.isPending || download.isSuccess}
              onClick={() => download.mutate()}
            >
              {download.isPending ? "Downloading…" : "Download locally"} ·{" "}
              {((remote.size ?? 0) / 1e9).toFixed(2)} GB
            </button>
            {remote.adapter_bytes && (
              <>
                <button
                  disabled={adapter.isPending || adapter.isSuccess}
                  onClick={() => adapter.mutate()}
                >
                  Download adapter · {(remote.adapter_bytes / 1e6).toFixed(2)}{" "}
                  MB
                </button>
                {adapter.error && <p role="alert">{adapter.error.message}</p>}
                {adapter.data && <p>{adapter.data.path}</p>}
              </>
            )}
            {run.course_blocker ? (
              <p>Course evaluation unavailable: {run.course_blocker}</p>
            ) : (
              <button onClick={() => toggle()}>
                Review Fundamentals evaluation
              </button>
            )}
            {download.error && <p role="alert">{download.error.message}</p>}
            {download.data && <p>{download.data.path}</p>}
          </>
        )}
    </>
  );
}
/**
 * Monitor the existing attempt. Checkpoint download and evaluation require
 * separate user actions; observing a completed job triggers neither.
 */
export function RemoteRun({
  run,
  active,
  token,
  open,
}: { run: Run; active: boolean } & Props) {
  const [logs, setLogs] = useState(false);
  const monitor = useMonitor(run, active, token, logs);
  const [evaluate, show] = useState(false);
  const remote = run.remote;
  if (!remote) return null;
  const recent = [...run.events].reverse();
  const last = recent.find((e) => e.device);
  const lr = recent.find(
    (e) => typeof e.learning_rate === "number",
  )?.learning_rate;
  const throughput = recent.find(
    (e) => typeof e.train_samples_per_second === "number",
  )?.train_samples_per_second;
  return (
    <>
      <section>
        <header>
          <h2>
            {remote.gpu} · {remote.stage}
          </h2>
          {remote.job_id && (
            <a
              href={
                "https://huggingface.co/jobs/" +
                remote.account +
                "/" +
                remote.job_id
              }
              target="_blank"
              rel="noreferrer"
            >
              Open HF job ↗
            </a>
          )}
        </header>
        {remote.stage === "training" && (
          <RunOverview
            key={run.id}
            run={run}
            active={active}
            interrupted={!!monitor.error}
          />
        )}
        <p>
          {remote.scoring && active
            ? "GPU finished · scoring locally"
            : remote.cancel_pending
              ? "Cancellation pending"
              : remote.state}{" "}
          ·{" "}
          {remote.released
            ? "Provider terminal"
            : active
              ? "Monitoring"
              : "Stopped"}{" "}
          · {remote.minutes} min timeout · ${remote.exposure.toFixed(4)} timeout
          estimate
        </p>
        {remote.elapsed_seconds != null && (
          <p>
            Elapsed {Math.floor(remote.elapsed_seconds / 60)}m{" "}
            {remote.elapsed_seconds % 60}s · runtime estimate $
            {(
              (Math.ceil(remote.elapsed_seconds / 60) * remote.hourly) /
              60
            ).toFixed(3)}{" "}
            · not billed cost
          </p>
        )}
        {monitor.error && (
          <p role="alert">
            Sync interrupted. Job may still be running. {monitor.error.message}
          </p>
        )}
        {remote.stage !== "training" && remote.observed && (
          <p>
            Last sync {new Date(remote.observed * 1000).toLocaleTimeString()} ·{" "}
            {last?.device ??
              (remote.stage === "evaluation"
                ? remote.gpu
                : "Waiting for device")}{" "}
            {String(last?.precision ?? "")}
          </p>
        )}
        {typeof lr === "number" && <p>Learning rate {lr.toExponential(3)}</p>}
        {typeof throughput === "number" && (
          <p>{throughput.toFixed(2)} training samples/s</p>
        )}
        {!run.recipe.data.split.validation && (
          <p>No validation series · 100% training</p>
        )}
        {active && (
          <button
            disabled={monitor.isFetching}
            onClick={() => void monitor.refetch()}
          >
            {monitor.error ? "Reconnect" : "Sync now"}
          </button>
        )}
        {remote.stage === "training" && remote.job_id && (
          <details onToggle={(e) => setLogs(e.currentTarget.open)}>
            <summary>Live logs · sanitized</summary>
            {logs && (
              <JobLogs
                id={run.id}
                active={active}
                token={token}
                live={monitor.data?.diagnostics}
                error={!!monitor.error}
                retry={() => void monitor.refetch()}
              />
            )}
          </details>
        )}
        <Checkpoint run={run} token={token} toggle={() => show(!evaluate)} />
        <details>
          <summary>Private storage</summary>
          <code>{remote.bucket}</code>
        </details>
      </section>
      {evaluate && (
        <Compute
          config={run.recipe}
          profile={run.profile}
          open={open}
          token={token}
          source={run.id}
        />
      )}
    </>
  );
}
