import { trainingSnapshot } from "../identity/runNaming";
import type { EditStep } from "./ReviewStep";
import type { Recipe } from "../../../api/client";
import { ArrowRight } from "lucide-react";
import { Compute } from "../../Compute";
import { Storage } from "../../Storage";
import { withLabel } from "../../experiments/OutputLabel";
import type { useBuilder } from "../../experiments/BuilderSummary";
import type { useExperimentSubmission } from "../../experiments/useExperimentSubmission";
import type { useExperimentDraft } from "../../experiments/useExperimentDraft";
type Props = {
  identityBlocked: boolean;
  reviewing: boolean;
  onReview: () => void;
  onEdit: EditStep;
  draft: ReturnType<typeof useExperimentDraft>;
  submission: ReturnType<typeof useExperimentSubmission>;
  preview: ReturnType<typeof useBuilder>;
  config: Recipe;
  remote: Recipe;
  local: Recipe;
  maskBlocked: boolean;
  token: string;
  open: (id: string) => void;
};
/** Provider changes never replace the pinned source or schedule with a different model. */
export function ComputeStep({
  draft,
  submission,
  preview,
  config,
  local,
  remote,
  maskBlocked,
  token,
  identityBlocked,
  reviewing,
  onReview,
  onEdit,
  open,
}: Props) {
  const { cloud, profile, invalid, change } = draft;
  const { warn, busy, message, check } = submission;
  const issues = preview.data?.issues;
  return (
    <>
      <fieldset hidden={reviewing} disabled={invalid}>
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
                  if (cloud === !!i) return;
                  if (
                    !confirm(
                      (cloud
                        ? "Return to Local? This clears the private destination from this draft and resets GPU, budget and evaluation settings."
                        : "Switch to Hugging Face Jobs? " +
                          (profile === "smoke"
                            ? "Smoke changes to Quick. "
                            : "")) +
                        " Storage defaults reset. Your model and selection stay unchanged. No job starts.",
                    )
                  )
                    return;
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
                      c.artifacts.save = structuredClone(preset.artifacts.save);
                    });
                }}
              >
                {label}
              </button>
            ))}
          </div>
          {!cloud && (
            <>
              <label>
                Local device
                <select
                  disabled={profile === "smoke"}
                  value={config.execution.device}
                  onChange={(e) => {
                    const device = e.target
                      .value as Recipe["execution"]["device"];
                    change((c) => {
                      c.execution.device = device;
                      c.execution.require_gpu = device !== "cpu";
                    });
                  }}
                >
                  <option value="auto">Automatic GPU</option>
                  <option value="cuda">NVIDIA · CUDA</option>
                  <option value="mps">Apple Silicon · MPS</option>
                  <option value="cpu" disabled>
                    CPU · debug YAML only
                  </option>
                </select>
              </label>
              <p>
                {profile === "smoke"
                  ? "Smoke uses synthetic events, no device."
                  : config.execution.device === "cpu"
                    ? "Explicit CPU debug configuration."
                    : "GPU required · no CPU fallback. Run doctor below to check availability."}
              </p>
            </>
          )}
          {cloud && (
            <p>
              Remote training requires at least 40 GB VRAM. Availability and
              credits are checked again at review.
            </p>
          )}
          {cloud && profile === "quick" && (
            <p>
              Quick uses real remote compute only after paid confirmation. Smoke
              is local only.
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
                    c.evaluation = e.target.checked ? remote.evaluation : null;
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
            identityBlocked={identityBlocked}
            reviewing={reviewing}
            onEdit={onEdit}
            onReview={onReview}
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
                    disabled={
                      identityBlocked || busy || invalid || profile === "smoke"
                    }
                    key={a}
                    onClick={() => void check(a, withLabel(config), profile)}
                  >
                    {a}
                  </button>
                ))}
              </div>
              <button
                disabled={identityBlocked || maskBlocked || busy || invalid}
                className="primary"
                onClick={() =>
                  void check("run", trainingSnapshot(config), profile)
                }
              >
                Review {profile} <ArrowRight size={15} />
              </button>
            </header>
            {message && <pre>{message}</pre>}
          </section>
        </>
      )}
    </>
  );
}
