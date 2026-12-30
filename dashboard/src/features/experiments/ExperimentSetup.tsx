import { TrainingNavigation } from "../training/TrainingNavigation";
import {
  stages,
  useTrainingNavigation,
} from "../training/hooks/useTrainingNavigation";
import { ModelStep } from "../training/steps/ModelStep";
import { DataStep } from "../training/steps/DataStep";
import { withLabel } from "./OutputLabel";
import { BuilderSummary, useBuilder } from "./BuilderSummary";
import { ArrowRight } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { api, rootID, type jobs } from "../../api/client";
import { named } from "../Selections";
import { saved } from "../useEditor";
import { z } from "zod";
import { Compute } from "../Compute";
import { Storage } from "../Storage";
import { TrainingStep } from "../training/steps/TrainingStep";
import type { ReactNode } from "react";
import type { Recipe } from "../../api/client";
import type { useExperimentDraft } from "./useExperimentDraft";
import type { useExperimentSubmission } from "./useExperimentSubmission";

export function ExperimentSetup({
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
  const issues = preview.data?.issues;

  const choices = useQuery({
    queryKey: ["selections", rootID],
    queryFn: () => api("selections", z.array(named)),
    staleTime: 0,
  });
  const selected = saved.safeParse(config.training.selection).data;

  const { warn, check, message, busy } = submission;

  const { go, step, heading } = useTrainingNavigation();
  const index = stages.indexOf(step);
  const before = stages[index - 1],
    after = stages[index + 1];
  const maskBlocked =
    !!selected &&
    (selected.model !== config.model.name ||
      selected.revision !== config.model.revision ||
      !choices.data?.some((x) => x.id === selected.id && !x.label?.archived));
  return (
    <>
      <TrainingNavigation step={step} go={go} disabled={invalid} />
      <h2 ref={heading} tabIndex={-1}>
        {step}
      </h2>
      {!invalid && <BuilderSummary config={config} preview={preview} />}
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
      <div hidden={step !== "Compute"}>
        <fieldset disabled={invalid}>
          <section>
            {Boolean(config.model.parent) && (
              <p>
                Continuing from verified checkpoint · local full SFT only · new
                optimizer
              </p>
            )}
            <div className="group" aria-label="Compute provider">
              {["Local", "Hugging Face Jobs"].map((label, i) => (
                <button
                  key={label}
                  disabled={Boolean(i && config.model.parent)}
                  aria-pressed={cloud === !!i}
                  className={cloud === !!i ? "selected" : ""}
                  onClick={() => {
                    warn("");
                    if (cloud !== !!i)
                      change((c) => {
                        const preset = i ? remote : local;
                        c.execution = structuredClone(preset.execution);
                        c.artifacts.model = i
                          ? {
                              repository: "YOUR_USERNAME/choose-new-output",
                              visibility: "private",
                            }
                          : null;
                        c.evaluation = null;
                        c.artifacts.save = structuredClone(
                          preset.artifacts.save,
                        );
                      });
                  }}
                >
                  {label}
                </button>
              ))}
            </div>
            {cloud && profile === "quick" && (
              <p>
                Quick uses real remote compute only after paid confirmation.
                Smoke is local only.
              </p>
            )}
            {cloud && (
              <label>
                <input
                  type="checkbox"
                  checked={!!config.evaluation}
                  disabled={
                    issues?.evaluation.some((i) => i.code !== "protocol") &&
                    !config.evaluation
                  }
                  onChange={(e) =>
                    change((c) => {
                      c.evaluation = e.target.checked
                        ? remote.evaluation
                        : null;
                    })
                  }
                />{" "}
                Configure separate Fundamentals evaluation
              </label>
            )}
          </section>
        </fieldset>
        {maskBlocked && (
          <p role="alert">
            Return to Model to verify your selection before reviewing training.
          </p>
        )}
        {cloud ? (
          invalid ? (
            <p role="alert">Correct the YAML to continue.</p>
          ) : (
            <Compute
              generation={draft.generation}
              change={change}
              config={withLabel(config)}
              blocked={maskBlocked || !issues || issues.training.length > 0}
              profile={profile}
              token={token}
              open={open}
            />
          )
        ) : (
          <>
            {!invalid && <Storage config={config} change={change} />}
            <section>
              <header>
                <div>
                  {["doctor", "validate", "prepare", "baseline"].map((a) => (
                    <button
                      disabled={busy || invalid || profile === "smoke"}
                      key={a}
                      onClick={() => void check(a, withLabel(config), profile)}
                    >
                      {a}
                    </button>
                  ))}
                </div>
                <button
                  disabled={maskBlocked || busy || invalid}
                  className="primary"
                  onClick={() => void check("run", withLabel(config), profile)}
                >
                  Review {profile} <ArrowRight size={15} />
                </button>
              </header>
              {message && <pre>{message}</pre>}
            </section>
          </>
        )}
      </div>
      <section>
        {" "}
        <details>
          <summary>Advanced settings & YAML</summary>
          <textarea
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
          {!cloud && !invalid && (
            <a
              download="recipe.yaml"
              href={"data:text/yaml;charset=utf-8," + encodeURIComponent(yaml)}
            >
              Export YAML
            </a>
          )}
          {!cloud && !invalid && (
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
      <div className="training-actions">
        {actions}
        {before && (
          <button disabled={invalid} onClick={() => go(before)}>
            Back to {before}
          </button>
        )}
        {after && after !== "Review" ? (
          <button
            className="primary"
            disabled={invalid}
            onClick={() => go(after)}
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
