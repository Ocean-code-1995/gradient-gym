import { StartingWeights } from "./StartingWeights";
import { OutputLabel, withLabel } from "./OutputLabel";
import { BuilderSummary, useBuilder } from "./BuilderSummary";
import { ArrowRight } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { api, rootID, type jobs } from "../../api/client";
import { named } from "../Selections";
import { saved } from "../useEditor";
import { z } from "zod";
import { Compute } from "../Compute";
import { Identity, Storage } from "../Storage";
import { InfoHint } from "../../ui/InfoHint";
import type { Recipe } from "../../api/client";
import type { useExperimentDraft } from "./useExperimentDraft";
import type { useExperimentSubmission } from "./useExperimentSubmission";

export function ExperimentSetup({
  rows,
  continueRun,
  draft,
  submission,
  local,
  remote,
  open,
  token,
}: {
  rows: z.infer<typeof jobs>;
  continueRun: (r: Recipe) => void;
  draft: ReturnType<typeof useExperimentDraft>;
  submission: ReturnType<typeof useExperimentSubmission>;
  local: Recipe;
  remote: Recipe;
  open: (id: string) => void;
  token: string;
}) {
  const { profile, cloud, choose, invalid, change, yaml } = draft;
  const config = draft.config ?? local;
  const preview = useBuilder(config, profile, token, !invalid);
  const issues = preview.data?.issues;
  const differences = preview.data?.deviations ?? [];
  const reference = !!config.evaluation && cloud;
  const choices = useQuery({
    queryKey: ["selections", rootID],
    queryFn: () => api("selections", z.array(named)),
    staleTime: 0,
  });
  const selected = saved.safeParse(config.training.selection).data;
  const low = config.training.optimizer === "adafactor";
  const { warn, check, message, busy } = submission;
  return (
    <>
      <fieldset disabled={invalid}>
        <Identity config={config} change={change} />
      </fieldset>
      {!invalid && <BuilderSummary config={config} preview={preview} />}
      <section>
        <header>
          <h2>
            Experiment setup <InfoHint topic="profile" />
          </h2>
          <b>01 / Configure</b>
        </header>
        <fieldset className="setup-fields" disabled={invalid}>
          <OutputLabel config={config} change={change} />
          <StartingWeights
            config={config}
            change={change}
            load={continueRun}
            rows={rows}
            token={token}
            open={open}
            models={preview.data?.models ?? [config.model.name]}
          />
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
                next.artifacts.checkpoint_name =
                  config.artifacts.checkpoint_name;
                draft.load(next, "quick");
              }}
            >
              Apply course reference
            </button>
          </details>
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
                      c.artifacts.save = structuredClone(preset.artifacts.save);
                    });
                }}
              >
                {label}
              </button>
            ))}
          </div>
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
                ? "Limited training and validation groups · review the schedule before launch"
                : "All grouped tasks · validation follows the configured split"}
            {cloud &&
              config.evaluation &&
              !issues?.evaluation.length &&
              " · Course evaluation requires separate approval"}
          </p>
          <h3>Model, training data and optimization</h3>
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
              Dataset · MBPP course or JSONL under data/
              <input
                value={config.data.dataset}
                onChange={(e) =>
                  change((c) => (c.data.dataset = e.target.value))
                }
              />
            </label>
            <label>
              Validation % · grouped by task
              <input
                type="number"
                min="0"
                max="99"
                value={Number((config.data.split.validation * 100).toFixed(6))}
                onChange={(e) =>
                  change((c) => {
                    const v = +e.target.value / 100;
                    c.data.split.validation = v;
                    c.data.split.train = Number(
                      (1 - v - Number(c.data.split.test ?? 0)).toFixed(8),
                    );
                  })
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
            <label>
              Microbatch
              <input
                type="number"
                min="1"
                value={config.training.batch.per_device}
                onChange={(e) =>
                  change(
                    (c) =>
                      (c.training.batch.per_device = Number(e.target.value)),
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
          <p>
            <label>
              SFT selection <InfoHint topic="weights" />
              <select
                disabled={Boolean(config.model.parent)}
                value={selected?.id ?? ""}
                onChange={(e) => {
                  const s = choices.data?.find((x) => x.id === e.target.value);
                  change((c) => {
                    if (
                      selected &&
                      s?.id !== selected.id &&
                      !confirm(
                        "Replace the current selection and its starting weights?",
                      )
                    )
                      return;
                    c.training.selection = s
                      ? { strategy: "saved", ...saved.parse(s) }
                      : { strategy: "full" };
                    if (s) {
                      c.model.name = s.model;
                      c.model.revision = s.revision;
                    }
                  });
                }}
              >
                <option value="">Full SFT</option>
                {choices.data
                  ?.filter((s) => !s.label?.archived || s.id === selected?.id)
                  .map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.label?.name ?? String(s.policy.strategy)} ·{" "}
                      {((100 * s.trainable) / s.total).toFixed(1)}% ·{" "}
                      {s.id.slice(0, 8)}
                    </option>
                  ))}
              </select>
            </label>
            {choices.error && "Could not read saved selections"}
            　·　TRL / NLL　·　Assistant only　·　
            {config.data.split.validation * 100}% validation
          </p>
        </fieldset>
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
      {cloud ? (
        invalid ? (
          <p role="alert">Correct the YAML to continue.</p>
        ) : (
          <Compute
            generation={draft.generation}
            change={change}
            config={withLabel(config)}
            blocked={!issues || issues.training.length > 0}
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
                disabled={busy || invalid}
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
    </>
  );
}
