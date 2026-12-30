import YAML from "yaml";
import { ExperimentIdentityHeader } from "../training/identity/ExperimentIdentityHeader";
import { trainingSnapshot, runLabel } from "../training/identity/runNaming";
import { ComputeStep } from "../training/steps/ComputeStep";
import { TrainingNavigation } from "../training/TrainingNavigation";
import {
  stages,
  type Step,
  useTrainingNavigation,
} from "../training/hooks/useTrainingNavigation";
import { ModelStep } from "../training/steps/ModelStep";
import { DataStep } from "../training/steps/DataStep";
import { BuilderSummary, useBuilder } from "./BuilderSummary";
import { useQuery } from "@tanstack/react-query";
import { api, rootID, type jobs } from "../../api/client";
import { named } from "../Selections";
import { adapter } from "../training/strategies/lora/contract";
import { saved } from "../useEditor";
import { z } from "zod";
import { TrainingStep } from "../training/steps/TrainingStep";
import { useCallback, useState, type ReactNode } from "react";
import type { Recipe } from "../../api/client";
import type { useExperimentDraft } from "./useExperimentDraft";
import type { useExperimentSubmission } from "./useExperimentSubmission";

export function ExperimentSetup({
  loading,
  historyError,
  initialStep,
  actions,
  rows,
  continueRun,
  draft,
  submission,
  local,
  remote,
  open,
  token,
}: {
  loading: boolean;
  historyError: boolean;
  initialStep: Step;
  actions: ReactNode;
  rows: z.infer<typeof jobs>;
  continueRun: (r: Recipe) => void;
  draft: ReturnType<typeof useExperimentDraft>;
  submission: ReturnType<typeof useExperimentSubmission>;
  local: Recipe;
  remote: Recipe;
  open: (id: string) => void;
  token: string;
}) {
  const { profile, cloud, invalid, change, yaml } = draft;
  const config = draft.config ?? local;
  const preview = useBuilder(config, profile, token, !invalid);

  const unnamed = !config.experiment.name.trim() || !runLabel(config)?.trim();
  const identityIssue = preview.error?.message.match(
    /experiment slug|experiment or run name/i,
  )
    ? preview.error.message
    : "";
  const identityBlocked = unnamed || !!identityIssue;
  const executable = YAML.stringify(trainingSnapshot(config));
  const choices = useQuery({
    queryKey: ["selections", rootID],
    queryFn: () => api("selections", z.array(named)),
    staleTime: 0,
  });
  const selected = saved.safeParse(config.training.selection).data;

  const { go, step, heading } = useTrainingNavigation(initialStep);
  const [session, restart] = useState(0);
  const [editingSplit, setEditingSplit] = useState(false);
  const reviewing = step === "Review";
  const onReview = useCallback(() => go("Review"), [go]);
  function navigate(next: Step) {
    if (editingSplit) return;
    if (reviewing) restart((n) => n + 1);
    submission.invalidate();
    go(next);
  }
  const index = stages.indexOf(step);
  const before = stages[index - 1],
    after = stages[index + 1];
  const lora = adapter.safeParse(config.training.selection).data;
  const maskBlocked =
    (!!lora && !lora.fingerprint) ||
    (!!selected &&
      (selected.model !== config.model.name ||
        selected.revision !== config.model.revision ||
        !choices.data?.some(
          (x) => x.id === selected.id && !x.label?.archived,
        )));
  return (
    <>
      {!reviewing && (
        <fieldset disabled={invalid}>
          <ExperimentIdentityHeader
            issue={identityIssue}
            config={config}
            change={change}
            groups={rows.map((r) => r.name)}
            loading={loading}
            error={historyError}
          />
        </fieldset>
      )}
      <TrainingNavigation
        step={step}
        go={navigate}
        disabled={invalid || editingSplit}
      />
      <h2 id="training-step" ref={heading} tabIndex={-1}>
        {step}
      </h2>
      {!reviewing && !invalid && (
        <BuilderSummary go={navigate} config={config} preview={preview} />
      )}
      <fieldset disabled={invalid}>
        <div hidden={step !== "Model"}>
          <ModelStep
            config={config}
            items={choices.data ?? []}
            loading={choices.isPending}
            error={!!choices.error}
            change={change}
            load={continueRun}
            rows={rows}
            token={token}
            open={open}
            models={preview.data?.models ?? [config.model.name]}
          />
        </div>
        <div hidden={step !== "Data"}>
          <DataStep
            pending={setEditingSplit}
            limits={preview.data?.schedule}
            config={config}
            change={change}
            open={open}
            profile={profile}
          />
        </div>
        <div hidden={step !== "Training"}>
          <TrainingStep
            config={config}
            draft={draft}
            preview={preview}
            remote={remote}
          />
        </div>
      </fieldset>
      {(step === "Compute" || reviewing) && (
        <ComputeStep
          identityBlocked={identityBlocked}
          key={session}
          reviewing={reviewing}
          onReview={onReview}
          onEdit={go}
          draft={draft}
          config={config}
          submission={submission}
          remote={remote}
          local={local}
          maskBlocked={maskBlocked}
          preview={preview}
          token={token}
          open={open}
        />
      )}
      <section hidden={reviewing && !invalid}>
        <details>
          <summary>Advanced settings & YAML</summary>
          <p>
            Draft YAML: a null run name uses automatic naming here. Training
            exports include the resolved name.
          </p>
          <textarea
            disabled={editingSplit}
            value={yaml}
            aria-label="Experiment YAML"
            onChange={(e) => draft.type(e.target.value)}
            onBlur={() => void draft.validate()}
          />
          {invalid && (
            <>
              <p role="status">
                {draft.pending
                  ? "Checking recipe…"
                  : "Leave the editor to validate YAML."}
              </p>
              <button onClick={draft.discard}>Discard YAML edits</button>
            </>
          )}
          {draft.issue && <p role="alert">{draft.issue}</p>}
          {!identityBlocked && !cloud && !invalid && (
            <a
              download="recipe.yaml"
              href={
                "data:text/yaml;charset=utf-8," + encodeURIComponent(executable)
              }
            >
              Export YAML
            </a>
          )}
          {!identityBlocked && !cloud && !invalid && (
            <button
              onClick={() =>
                void navigator.clipboard.writeText(
                  "gradient-gym run recipe.yaml --profile " + profile,
                )
              }
            >
              Copy CLI
            </button>
          )}
        </details>
      </section>
      <div hidden={reviewing} className="training-actions">
        <fieldset disabled={editingSplit || identityBlocked}>
          {actions}
        </fieldset>
        {before && (
          <button
            disabled={invalid || editingSplit}
            onClick={() => navigate(before)}
          >
            Back to {before}
          </button>
        )}
        {after && after !== "Review" ? (
          <button
            className="primary"
            disabled={invalid || editingSplit}
            onClick={() => navigate(after)}
          >
            Next: {after}
          </button>
        ) : (
          <span>Choose a review above to continue.</span>
        )}
      </div>
    </>
  );
}
