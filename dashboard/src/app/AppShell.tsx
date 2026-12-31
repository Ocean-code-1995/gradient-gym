import { EvaluationWorkspace } from "../features/evaluation/workspace/Workspace";
import { NewRunDialog } from "../features/training/newRun/NewRunDialog";
import { freshRecipe } from "../features/training/identity/runNaming";
import type { Step } from "../features/training/hooks/useTrainingNavigation";
import { TrainingWorkspace } from "../features/training/TrainingWorkspace";
import { Workspace, DraftBar, type Draft } from "../features/Workspace";
import { Datasets, Overview } from "../features/Overview";
import { Navigation, destinations } from "./Navigation";
import { Library, type ModelRef } from "../features/Library";
import { Selections } from "../features/Selections";
import { saved, type Saved } from "../features/useEditor";
import { Checkpoints } from "../features/Checkpoints";
import { Analysis } from "../features/Analysis";
import { RunDetail } from "../features/runs/RunDetail";
import { LocalReview } from "../features/experiments/LocalReview";
import { useRun } from "../features/runs/useRun";
import { PendingAttempt } from "../features/compute/PendingAttempt";
import { ExperimentSetup } from "../features/experiments/ExperimentSetup";
import { useExperimentDraft } from "../features/experiments/useExperimentDraft";
import { useExperimentSubmission } from "../features/experiments/useExperimentSubmission";
import { CompareWorkspace } from "../features/contrasts/Workspace";
import { Explorer } from "../features/Explorer";
import { rootID } from "../api/client";
import { useState, useEffect } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity } from "lucide-react";
import { api, session, jobs } from "../api/client";

/** Route by URL hash and poll run summaries independently of the detail stream. */
export function App() {
  const client = useQueryClient();
  const [saving, setSaving] = useState(false);
  const [creating, create] = useState(false);
  const [theme, setTheme] = useState(localStorage.getItem("theme") ?? "dark");
  const [initialStep, resumeAt] = useState<Step>("Model");
  const [navigation, advance] = useState(0);
  const [route, select] = useState(location.hash.slice(1) || "training");
  const source = /^evaluation\/([a-f0-9]{32})$/.exec(route)?.[1];
  const [path, params] = route.split("?");
  const page =
    path === "compare"
      ? "compare"
      : source || path === "evaluation"
        ? "evaluation"
        : route;
  const [item, save] = useState<Draft>();
  const workspace = page === "experiments";
  const exploring = page === "explorer";
  const analyzing = page === "analysis";
  const [model, pick] = useState<ModelRef>();
  const library = page === "models";
  const [copy, reopen] = useState<{ s: Saved; match: boolean }>();
  const selecting = page === "selections";
  const id = Object.hasOwn(destinations, page) ? "" : page;
  useEffect(() => {
    document.querySelector<HTMLElement>("main h1")?.focus();
    create(false);
  }, [page]);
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
    resumeAt("Model");
    key ||= "training";
    if (key !== "analysis") reopen(undefined);
    advance((n) => n + 1);
    location.hash = key;
    select(key);
    submission.invalidate();
  }
  const submission = useExperimentSubmission(auth.data?.token ?? "", open);
  const { review, error } = submission;
  const draft = useExperimentDraft(
    auth.data ? freshRecipe(auth.data.recipe) : undefined,
    auth.data?.token ?? "",
    submission.invalidate,
    item?.generation ? item : undefined,
  );

  function promote(s: Saved) {
    if (draft.invalid) {
      alert("Resolve YAML edits first");
      return;
    }
    if (
      draft.dirty &&
      !confirm(
        "Keep draft settings and replace its starting weights and selection?",
      )
    )
      return;
    draft.change((c) => {
      delete c.model.parent;
      c.model.name = s.model;
      c.model.revision = s.revision;
      c.training.selection = { strategy: "saved", ...saved.parse(s) };
    });
    open("training");
  }
  useEffect(() => {
    localStorage.setItem("theme", theme);
    document.documentElement.dataset.theme = theme;
  }, [theme]);
  useEffect(() => {
    const navigate = () => {
      select(location.hash.slice(1) || "training");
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
      {creating && (
        <NewRunDialog
          saving={saving}
          key={page + ":" + draft.generation}
          template={auth.data.recipe}
          token={token}
          history={history}
          dirty={draft.dirty}
          close={() => create(false)}
          apply={({ recipe, profile, item }) => {
            create(false);
            save(item);
            draft.load(recipe, profile);
            open("training");
            requestAnimationFrame(() =>
              document.getElementById("training-step")?.focus(),
            );
          }}
        />
      )}
      <Navigation
        start={() => create(true)}
        page={page}
        rows={history.data ?? []}
        open={open}
      />
      <main>
        <PendingAttempt open={open} />
        <header>
          <span>
            Workspace　/　
            {id ? "Run detail" : (destinations[page] ?? "Run builder")}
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
        <h1 tabIndex={-1}>
          {id
            ? (run?.name ?? "Run detail")
            : (destinations[page] ??
              draft.config?.experiment.name ??
              "Run builder")}{" "}
          <Activity />
        </h1>
        {current.stale && <p>Connection interrupted · restoring history</p>}
        {(error || current.error || history.error) && (
          <p role="alert">
            {error || current.error?.message || history.error?.message}
          </p>
        )}
        {page === "overview" || page === "live" ? (
          <Overview
            open={open}
            rows={history.data ?? []}
            live={page === "live"}
          />
        ) : page === "datasets" ? (
          <Datasets
            cloud={draft.cloud}
            choose={(name) => {
              if (draft.invalid) {
                alert("Resolve YAML edits first");
                return;
              }
              draft.change((c) => {
                c.data.dataset = name;
                c.data.revision = "main";
              });
              open("training");
            }}
          />
        ) : workspace ? (
          <Workspace
            rows={history.data ?? []}
            token={token}
            open={open}
            load={(d) => {
              if (draft.dirty && !confirm("Replace current settings?")) return;
              save(d);
              draft.load(d.recipe, d.profile);
              open("training");
            }}
          />
        ) : page === "compare" ? (
          <CompareWorkspace
            token={token}
            rows={history.data ?? []}
            params={new URLSearchParams(params)}
            open={open}
          />
        ) : page === "evaluation" ? (
          <EvaluationWorkspace
            key={route}
            reference={new URLSearchParams(params).get("r") ?? undefined}
            source={source ?? new URLSearchParams(params).get("c") ?? undefined}
            local={auth.data.recipe}
            remote={auth.data.remote_preset}
            rows={history.data ?? []}
            token={token}
            open={open}
          />
        ) : page === "checkpoints" ? (
          <Checkpoints
            rows={history.data ?? []}
            token={token}
            open={open}
            load={(r) => {
              if (
                !draft.dirty ||
                confirm("Replace draft with a new local training run?")
              ) {
                save(undefined);
                draft.load(r, "quick");
                open("training");
              }
            }}
          />
        ) : selecting ? (
          <Selections
            token={token}
            promote={promote}
            edit={(s, match) => {
              pick({ name: s.model, revision: s.revision });
              reopen({ s, match });
              open("analysis");
            }}
          />
        ) : library ? (
          <Library
            token={token}
            choose={(m, scan) => {
              if (scan) {
                pick(m);
                open("analysis");
                return;
              }
              if (
                draft.invalid ||
                (draft.dirty &&
                  !confirm(
                    "Replace the starting model and clear the selection?",
                  ))
              )
                return;
              draft.change((c) => {
                delete c.model.parent;
                c.model = { ...c.model, name: m.name, revision: m.revision };
                c.training.selection = { strategy: "full" };
              });
              open("training");
            }}
          />
        ) : analyzing ? (
          <Analysis token={token} model={model} promote={promote} copy={copy} />
        ) : exploring ? (
          <Explorer token={token} open={open} rows={history.data ?? []} />
        ) : review ? (
          <LocalReview
            submission={submission}
            edit={(step) => {
              resumeAt(step);
              submission.invalidate();
            }}
          />
        ) : run ? (
          <RunDetail
            key={id + navigation}
            run={run}
            active={current.active}
            theme={theme}
            token={token}
            open={open}
            rows={history.data ?? []}
            duplicate={(d) => {
              if (draft.dirty && !confirm("Replace current settings?")) return;
              save(d);
              draft.load(d.recipe, d.profile);
              open("training");
            }}
            check={submission.check}
          />
        ) : id ? (
          <p>Reading run…</p>
        ) : (
          <TrainingWorkspace open={open} reset={() => create(true)}>
            <ExperimentSetup
              loading={history.isPending}
              historyError={!!history.error}
              initialStep={initialStep}
              actions={
                <DraftBar
                  saving={setSaving}
                  item={item}
                  save={(d) => {
                    save(d);
                    void client.invalidateQueries({
                      queryKey: ["drafts", rootID],
                    });
                  }}
                  config={draft.config ?? auth.data.recipe}
                  profile={draft.profile}
                  token={token}
                  invalid={draft.invalid}
                />
              }
              rows={history.data ?? []}
              continueRun={(r) => {
                save(undefined);
                draft.load(r, "quick");
                advance((n) => n + 1);
              }}
              key={"setup-" + navigation}
              draft={draft}
              submission={submission}
              local={auth.data.recipe}
              remote={auth.data.remote_preset}
              token={token}
              open={open}
            />
          </TrainingWorkspace>
        )}
      </main>
    </div>
  );
}
