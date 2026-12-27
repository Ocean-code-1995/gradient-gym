import { useRun } from "./features/runs/useRun";
import { PendingAttempt } from "./features/compute/PendingAttempt";
import { ExperimentSetup } from "./features/experiments/ExperimentSetup";
import { useExperimentDraft } from "./features/experiments/useExperimentDraft";
import { useExperimentSubmission } from "./features/experiments/useExperimentSubmission";
import { RemoteRun } from "./features/Compute";
import { Explorer } from "./features/Explorer";
import { Verify } from "./features/Storage";
import { profileSummary } from "./profiles";
import { rootID } from "./api/client";
import { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  QueryClient,
  QueryClientProvider,
  useQuery,
} from "@tanstack/react-query";
import { Activity, Plus, Orbit } from "lucide-react";
import { z } from "zod";
import YAML from "yaml";
import { api, session, jobs } from "./api/client";
import { InfoHint } from "./ui/InfoHint";
import { Results } from "./features/Results";
import "@fontsource-variable/geist";
import "@fontsource-variable/geist-mono";
import "./style.css";

export function App() {
  const [theme, setTheme] = useState(localStorage.getItem("theme") ?? "dark");
  const [navigation, advance] = useState(0);
  const [page, select] = useState(location.hash.slice(1));
  const exploring = page === "explorer";
  const id = exploring ? "" : page;
  const auth = useQuery({
    queryKey: ["session"],
    queryFn: () => api("session", session),
    staleTime: Infinity,
  });
  const history = useQuery({
    queryKey: ["jobs"],
    queryFn: () => api("runs", jobs),
    refetchInterval: 2500,
  });
  const current = useRun(id);
  function open(key: string) {
    advance((n) => n + 1);
    location.hash = key;
    select(key);
    submission.invalidate();
  }
  const submission = useExperimentSubmission(auth.data?.token ?? "", open);
  const { review, warn, error, busy, wait, check, start } = submission;
  const draft = useExperimentDraft(
    auth.data?.recipe,
    auth.data?.token ?? "",
    submission.invalidate,
  );

  useEffect(() => {
    localStorage.setItem("theme", theme);
    document.documentElement.dataset.theme = theme;
  }, [theme]);
  useEffect(() => {
    const navigate = () => {
      select(location.hash.slice(1));
      submission.invalidate();
    };
    window.addEventListener("hashchange", navigate);
    return () => window.removeEventListener("hashchange", navigate);
  }, []);
  if (!auth.data)
    return <main>{auth.error?.message ?? "Connecting to Gradient Gym…"}</main>;
  const token = auth.data.token;
  const run = current.data;
  return (
    <div className="layout">
      <aside>
        <h2>
          <Orbit /> Gradient Gym
        </h2>
        <button className="primary" onClick={() => open("")}>
          <Plus size={16} /> New experiment
        </button>
        <button
          className={exploring ? "selected" : ""}
          onClick={() => open("explorer")}
        >
          Experiment Explorer
        </button>
        <small>RUN HISTORY</small>
        {history.data?.map((r) => (
          <button
            className={"entry " + (r.id === id ? "selected" : "")}
            key={r.id}
            onClick={() => open(r.id)}
          >
            {r.label} · {r.name}
            <span>
              {r.profile} · {r.stage} · {r.id.slice(0, 6)}
            </span>
          </button>
        ))}
      </aside>
      <main>
        <PendingAttempt open={open} />
        <header>
          <span>
            Workspace　/　
            {exploring ? "Explorer" : id ? "Run detail" : "New experiment"}
          </span>
          <label>
            Output root{" "}
            <select
              value={rootID}
              onChange={(e) => {
                if (
                  (!draft.dirty && !review && !id) ||
                  window.confirm(
                    "Switch output root? Unsaved changes and reviews will be discarded.",
                  )
                ) {
                  advance((n) => n + 1);
                  submission.invalidate();
                  location.assign(
                    "?root=" + encodeURIComponent(e.target.value),
                  );
                }
              }}
            >
              {Object.entries(auth.data.roots).map(([key, name]) => (
                <option value={key} key={key}>
                  {name}
                </option>
              ))}
            </select>
          </label>
          <select
            aria-label="Appearance"
            value={theme}
            onChange={(e) => setTheme(e.target.value)}
          >
            {["dark", "light", "system"].map((v) => (
              <option key={v}>{v}</option>
            ))}
          </select>
        </header>
        <h1>
          {exploring ? "Experiment Explorer" : (run?.name ?? "MBPP experiment")}{" "}
          <Activity />
        </h1>
        {current.stale && <p>Connection interrupted · restoring history</p>}
        {(error || current.error || history.error) && (
          <p role="alert">
            {error || current.error?.message || history.error?.message}
          </p>
        )}
        {exploring ? (
          <Explorer token={token} open={open} rows={history.data ?? []} />
        ) : review ? (
          <section>
            <h2>
              Review · {review.mode} / {review.action}
            </h2>
            <p>
              {review.mode === "smoke"
                ? "Offline simulation. No GPU or model."
                : "Local execution only. May download public weights and datasets. Real runs require a GPU and Docker."}
            </p>
            {review.source && (
              <p>
                Source: {review.source} ·{" "}
                {review.action === "resume"
                  ? "Starts training from the original base; reuses compatible baseline scores."
                  : "Evaluation only, no training."}
              </p>
            )}
            <p>{profileSummary(review.effective, review.action)}</p>
            <p>UTC preview · time assigned at launch · size unknown</p>
            <code>{review.preview}</code>
            {(!review.cfg.artifacts.save.checkpoints ||
              !review.cfg.artifacts.save.prepared_dataset) && (
              <p>
                Reduced retention prevents later evaluation. Explicit prepare
                jobs keep prepared data.
              </p>
            )}
            <pre>{YAML.stringify(review.cfg)}</pre>
            <button onClick={submission.invalidate}>Back</button>
            <button
              className="primary"
              disabled={busy}
              onClick={() => void start()}
            >
              Confirm {review.action}
            </button>
          </section>
        ) : run ? (
          <>
            <section>
              <header>
                <span>
                  {run.label} · {run.created.slice(0, 19)} UTC
                </span>
                {run.source && (
                  <button onClick={() => open(run.source!)}>Source run</button>
                )}
                {current.active && !run.remote && (
                  <button
                    disabled={busy}
                    onClick={async () => {
                      wait(true);
                      try {
                        await api(
                          "runs/" + run.id + "/recover",
                          z.object({ status: z.string() }),
                          {},
                          token,
                        );
                        warn("");
                        await current.refetch();
                      } catch (e) {
                        warn(String(e));
                      } finally {
                        wait(false);
                      }
                    }}
                  >
                    Recover stopped worker
                  </button>
                )}
                <Verify key={id} id={id} />
              </header>
              <p>
                Checkpoint:{" "}
                {run.remote?.revision
                  ? "private Hub"
                  : run.candidate
                    ? "saved"
                    : "not available"}{" "}
                · Prepared data: {run.prepared ? "saved" : "not available"}
              </p>
              {history.data
                ?.filter((x) => x.source === id)
                .map((x) => (
                  <button key={x.id} onClick={() => open(x.id)}>
                    {x.action} · {x.id.slice(0, 8)}
                  </button>
                ))}
            </section>
            {run.remote && (
              <RemoteRun
                key={id + navigation}
                run={run}
                active={current.active}
                token={token}
                open={open}
              />
            )}
            <Results
              key={id}
              run={run}
              theme={theme}
              active={current.active}
              token={token}
              resume={() => void check("resume", run.recipe, run.profile, id)}
              retest={(fresh) =>
                void check(
                  fresh ? "fresh" : "evaluate",
                  run.recipe,
                  run.profile,
                  id,
                )
              }
            />
          </>
        ) : id ? (
          <p>Reading run…</p>
        ) : (
          <ExperimentSetup
            key={navigation}
            draft={draft}
            submission={submission}
            local={auth.data.recipe}
            remote={auth.data.remote_preset}
            token={token}
            open={open}
          />
        )}
      </main>
    </div>
  );
}
const root = document.getElementById("root");
if (root)
  createRoot(root).render(
    <QueryClientProvider client={new QueryClient()}>
      <App />
    </QueryClientProvider>,
  );
