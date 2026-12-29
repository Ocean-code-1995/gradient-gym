import { BuilderSummary } from "./BuilderSummary";
import { ArrowRight } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { api, rootID } from "../../api/client";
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
  draft,
  submission,
  local,
  remote,
  open,
  token,
}: {
  draft: ReturnType<typeof useExperimentDraft>;
  submission: ReturnType<typeof useExperimentSubmission>;
  local: Recipe;
  remote: Recipe;
  open: (id: string) => void;
  token: string;
}) {
  const { profile, cloud, choose, invalid, change, yaml } = draft;
  const config = draft.config ?? local;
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
      {!invalid && (
        <BuilderSummary config={config} profile={profile} token={token} />
      )}
      <section>
        <header>
          <h2>
            Experiment setup <InfoHint topic="profile" />
          </h2>
          <b>01 / Configure</b>
        </header>
        <fieldset className="setup-fields" disabled={invalid}>
          <label>
            Checkpoint name
            <input
              value={String(config.artifacts.checkpoint_name ?? "")}
              placeholder="Defaults to run label"
              onChange={(e) =>
                change(
                  (c) => (c.artifacts.checkpoint_name = e.target.value || null),
                )
              }
            />
          </label>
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
                  if (i && (low || config.model.name !== "Qwen/Qwen3-1.7B")) {
                    warn(
                      "Select Qwen3-1.7B and AdamW before switching to HF Jobs.",
                    );
                    return;
                  }
                  warn("");
                  if (cloud !== !!i)
                    change((c) => {
                      const preset = i ? remote : local;
                      c.execution = structuredClone(preset.execution);
                      c.artifacts.model = preset.artifacts.model;
                      c.evaluation = preset.evaluation;
                      c.artifacts.save = structuredClone(preset.artifacts.save);
                    });
                }}
              >
                {label}
              </button>
            ))}
          </div>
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
            {cloud && " · Course evaluation requires separate approval"}
          </p>
          <h3>Model, training data and optimization</h3>
          <div className="grid">
            <label>
              Optimizer
              <select
                disabled={cloud}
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
              Base model
              <select
                disabled={cloud || Boolean(config.model.parent)}
                value={config.model.name}
                onChange={(e) =>
                  change((c) => {
                    if (
                      selected &&
                      !confirm(
                        "Changing the model clears this selection. Continue?",
                      )
                    )
                      return;
                    c.training.selection = { strategy: "full" };
                    c.model.name = e.target.value;
                    c.model.revision = "main";
                  })
                }
              >
                {["Qwen/Qwen3-1.7B", "Qwen/Qwen3-0.6B"].map((v) => (
                  <option key={v}>{v}</option>
                ))}
              </select>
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
            config={config}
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
                    onClick={() => void check(a, config, profile)}
                  >
                    {a}
                  </button>
                ))}
              </div>
              <button
                disabled={busy || invalid}
                className="primary"
                onClick={() => void check("run", config, profile)}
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
