import { DiagnosticsSettings } from "../../optimization/DiagnosticsSettings";
import type { Recipe } from "../../../api/client";
import type { Step } from "../hooks/useTrainingNavigation";
import { ReviewedWeights } from "../../compute/ReviewedWeights";
import { selection } from "../../jobsTransport";

export type EditStep = (step: Exclude<Step, "Review">) => void;
/** Render only the normalized snapshot. Editing always leaves the approval behind. */
export function ReviewStep({
  config,
  edit,
}: {
  config: Recipe;
  edit?: EditStep | undefined;
}) {
  const { model, data, training, execution, experiment, artifacts } = config;
  const weights = selection.safeParse(training.selection);
  const split = data.split;
  const rows = [
    ["Model", model.name + " · " + String(model.revision ?? "main")],
    [
      "Data",
      data.dataset +
        " · " +
        String(data.revision ?? "local") +
        " · " +
        Number((split.validation * 100).toFixed(4)) +
        "% validation · split seed " +
        String(split.seed ?? "default"),
    ],
    [
      "Training",
      experiment.name +
        " / " +
        (experiment.run_name || "training") +
        " · Seed " +
        experiment.seed +
        " · SFT · assistant only · " +
        training.loss.name +
        " · " +
        String(training.optimizer ?? "default") +
        " · LR " +
        training.learning_rate +
        " · batch " +
        training.batch.per_device +
        " × " +
        training.batch.gradient_accumulation_steps,
    ],
    [
      "Compute",
      execution.provider +
        " · " +
        (execution.training?.hardware ?? execution.device) +
        " · Output: " +
        String(artifacts.checkpoint_name ?? "automatic"),
    ],
  ] as const;
  return (
    <div className="review-inputs">
      {edit && (
        <header>
          <strong>
            {experiment.name} / {experiment.run_name}
          </strong>
          <button
            onClick={() => {
              edit("Model");
              requestAnimationFrame(() =>
                document.getElementById("experiment-name")?.focus(),
              );
            }}
          >
            Edit identity
          </button>
        </header>
      )}
      {rows.map(([step, value]) => (
        <div key={step}>
          <header>
            <strong>{step}</strong>
            {edit && <button onClick={() => edit(step)}>Edit {step}</button>}
          </header>
          <p>{value}</p>
          {step === "Training" && (
            <DiagnosticsSettings value={training.diagnostics} />
          )}
          {step === "Model" && weights.success && (
            <ReviewedWeights selection={weights.data} />
          )}
        </div>
      ))}
    </div>
  );
}
