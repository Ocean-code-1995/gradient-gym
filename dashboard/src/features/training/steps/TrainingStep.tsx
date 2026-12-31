import { DiagnosticsSettings } from "../../optimization/DiagnosticsSettings";
import { useState } from "react";
import { rateMessage, type Advisory } from "../../../profiles";
import { TrainingMetadata } from "../../Storage";
import { OutputLabel } from "../../experiments/OutputLabel";
import { InfoHint } from "../../../ui/InfoHint";
import { saved } from "../../useEditor";
import type { Recipe } from "../../../api/client";
import type { useBuilder } from "../../experiments/BuilderSummary";
import type { useExperimentDraft } from "../../experiments/useExperimentDraft";
/** Apply settings through the shared draft; the server resolves the effective schedule. */
export function TrainingStep({
  config,
  remote,
  draft,
  preview,
}: {
  config: Recipe;
  remote: Recipe;
  draft: ReturnType<typeof useExperimentDraft>;
  preview: ReturnType<typeof useBuilder>;
}) {
  const { profile, choose, cloud, change } = draft;
  const advisory = preview.data?.schedule.advisory;
  const issues = preview.data?.issues;
  const differences = preview.data?.deviations ?? [];
  const reference = !!config.evaluation && cloud;

  const selected = saved.safeParse(config.training.selection).data;
  const low = config.training.optimizer === "adafactor";

  return (
    <>
      {" "}
      <TrainingMetadata config={config} change={change} />
      <section>
        <h2>
          Schedule <InfoHint topic="profile" />
        </h2>
        <OutputLabel config={config} change={change} />
        <details>
          <summary>
            {reference && preview.data && !differences.length
              ? "Course reference"
              : "Custom experiment"}{" "}
            · Compare with course reference
          </summary>
          <p>
            Qwen3-1.7B · Full SFT · AdamW · MBPP teacher traces · HF Jobs.
            Reference settings do not establish certificate eligibility.
          </p>
          <p>
            Different inputs:{" "}
            {preview.data ? differences.join(", ") || "None" : "Checking…"}
          </p>
          <button
            onClick={() => {
              if (
                !confirm(
                  "Replace starting weights, selection, data, optimizer, schedule, seed and compute with the HF course reference? This resets the private destination and keeps your experiment and manual label.",
                )
              )
                return;
              const next = structuredClone(remote);
              next.experiment = {
                ...config.experiment,
                seed: remote.experiment.seed,
              };
              next.artifacts.checkpoint_name = config.artifacts.checkpoint_name;
              draft.load(next, "quick");
            }}
          >
            Apply course reference
          </button>
        </details>

        <div className="group">
          {(cloud
            ? ["quick", "development"]
            : ["smoke", "quick", "development"]
          ).map((v) => (
            <button
              className={profile === v ? "selected" : ""}
              key={v}
              onClick={() => choose(v)}
            >
              {v}
            </button>
          ))}
        </div>
        <p>
          {profile === "smoke"
            ? "Synthetic replay · no compute"
            : profile === "quick"
              ? "Limited groups · Quick keeps your model and strategy"
              : "All grouped tasks · validation follows the configured split"}
          {cloud &&
            config.evaluation &&
            !issues?.evaluation.length &&
            " · Course evaluation requires separate approval"}
        </p>
        <h3>Optimization</h3>
        <div className="grid">
          <label>
            Optimizer
            <select
              value={low ? "adafactor" : "adamw_torch"}
              onChange={(e) =>
                change((c) => {
                  c.training.optimizer = e.target.value;
                })
              }
            >
              <option value="adamw_torch">AdamW · reference</option>
              <option value="adafactor">Adafactor · lower memory</option>
            </select>
          </label>
          <label>
            Accumulation steps
            <input
              type="number"
              min="1"
              value={config.training.batch.gradient_accumulation_steps}
              onChange={(e) =>
                change(
                  (c) =>
                    (c.training.batch.gradient_accumulation_steps = Number(
                      e.target.value,
                    )),
                )
              }
            />
          </label>

          <label>
            Learning rate
            <input
              type="number"
              step="any"
              value={config.training.learning_rate}
              onChange={(e) =>
                change(
                  (c) => (c.training.learning_rate = Number(e.target.value)),
                )
              }
            />
          </label>
          {advisory && advisory.value === config.training.learning_rate && (
            <Warning
              key={JSON.stringify([advisory, config.training.selection])}
              advisory={advisory}
              apply={() =>
                change((c) => {
                  c.training.learning_rate = advisory.reference;
                })
              }
            />
          )}
          <label>
            Microbatch
            <input
              type="number"
              min="1"
              value={config.training.batch.per_device}
              onChange={(e) =>
                change(
                  (c) => (c.training.batch.per_device = Number(e.target.value)),
                )
              }
            />
          </label>
        </div>
        {!cloud && !config.model.parent && profile !== "smoke" && (
          <button
            onClick={() => {
              if (
                selected &&
                !confirm("Switch to Quick and clear this selection?")
              )
                return;
              change((c) => {
                c.training.selection = { strategy: "full" };
                c.model.name = "Qwen/Qwen3-0.6B";
                c.model.revision = "main";
                c.training.optimizer = "adafactor";
                c.training.batch = {
                  per_device: 1,
                  gradient_accumulation_steps: 1,
                };
              });
              choose("quick");
            }}
          >
            Use local Quick · 0.6B · Adafactor, batch 1
          </button>
        )}
        <DiagnosticsSettings
          value={config.training.diagnostics}
          change={(p) =>
            change((c) => {
              c.training.diagnostics = p;
            })
          }
          preview={preview.data?.diagnostics}
          smoke={profile === "smoke"}
        />
      </section>
    </>
  );
}

function Warning({
  advisory,
  apply,
}: {
  advisory: Advisory;
  apply: () => void;
}) {
  const [kept, keep] = useState(false);
  return (
    <div>
      <p role="status">{rateMessage(advisory)}</p>
      <button type="button" onClick={apply}>
        Use reference rate
      </button>
      <button type="button" aria-pressed={kept} onClick={() => keep(true)}>
        {kept ? "Keeping" : "Keep"} {advisory.value}
      </button>
    </div>
  );
}
