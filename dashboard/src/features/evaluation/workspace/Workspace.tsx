import { EvaluationHistory } from "./EvaluationHistory";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { z } from "zod";
import { api, rootID, run, type Recipe, type jobs } from "../../../api/client";
import { Compute } from "../../Compute";
import {
  ModelPicker,
  model,
  original,
  type Model,
  type Pair,
} from "./ModelPicker";
import { Review } from "./Review";

export type Props = {
  local: Recipe;
  remote: Recipe;
  rows: z.infer<typeof jobs>;
  token: string;
  open: (key: string) => void;
  reference?: string | undefined;
  source?: string | undefined;
};
/** Fetch metadata only. A missing deep link never silently selects a different model. */
export function EvaluationWorkspace(props: Props) {
  const list = useQuery({
    queryKey: ["benchmark", rootID, props.source],
    queryFn: () => api("benchmark/models", z.array(model)),
    retry: false,
  });
  if (!list.data)
    return <section>{list.error?.message ?? "Reading checkpoints…"}</section>;
  const candidate = props.source
    ? list.data.find((m) => m.id === props.source)
    : list.data.find((m) => m.group);
  return (
    <>
      {props.source && !candidate && (
        <p role="alert">Checkpoint unavailable. Choose another candidate.</p>
      )}
      <Setup
        key={props.source ?? "new"}
        {...props}
        choices={list.data}
        initial={candidate}
      />
      <EvaluationHistory rows={props.rows} open={props.open} />
    </>
  );
}
function Setup({
  choices,
  reference,
  initial,
  local,
  remote,
  rows,
  token,
  open,
}: Props & { choices: Model[]; initial: Model | undefined }) {
  const [pair, set] = useState<Pair>({
    reference:
      reference === undefined
        ? original(initial)
        : (choices.find((m) => m.id === reference)?.id ?? ""),
    candidate: initial?.id ?? "",
    seed: 42,
    temperature: 0.8,
    max_tokens: 512,
    reuse: null,
  });
  const [profile, choose] = useState("quick");
  const [cloud, useCloud] = useState(initial?.location === "Private Hub");
  const [course, official] = useState(false);
  const [step, go] = useState(1);
  const cand = choices.find((x) => x.id === pair.candidate);
  const ref = choices.find((x) => x.id === pair.reference);
  const match = !!cand?.group && original(cand) === pair.reference;
  const reason = !match
    ? "Select a trained checkpoint and its pinned original base."
    : (cand?.course_blocker ?? "Course requires verified Jobs weights.");
  const valid =
    !!pair.reference && !!pair.candidate && pair.reference !== pair.candidate;
  const training = useQuery({
    queryKey: ["course-source", rootID, cand?.id],
    enabled: course && !reason,
    queryFn: () => api("runs/" + cand!.id, run),
  });
  function change(values: Partial<Pair>) {
    set({ ...pair, reuse: null, ...values });
    official(false);
  }
  const cfg = structuredClone(cloud ? remote : local);
  cfg.evaluation = null;
  cfg.artifacts.model = null;
  cfg.artifacts.checkpoint_name = null;
  cfg.experiment.name = cand?.group ?? "mbpp-comparison";
  cfg.experiment.run_name =
    "MBPP · " +
    (cand?.label ?? pair.candidate.split("/").at(-1)?.split("@")[0]);
  cfg.experiment.seed = pair.seed;
  if (cand?.group) cfg.model = { name: cand.model, revision: cand.base };
  const blocked = cloud && [ref, cand].some((x) => x?.location === "Local");
  const count = profile === "quick" ? 8 : 257 * 3;
  return (
    <>
      <section>
        <header>
          <h2>Compare models</h2>
          <b>
            {step} / 4 · {["Models", "Benchmark", "Compute & review"][step - 1]}
          </b>
        </header>
        <div className="group">
          {["Models", "Benchmark", "Compute"].map((name, i) => (
            <button
              key={name}
              disabled={step < i + 1}
              aria-pressed={step === i + 1}
              onClick={() => go(i + 1)}
            >
              {i + 1} · {name}
            </button>
          ))}
          <span>4 · Review</span>
        </div>
        {step === 1 ? (
          <>
            <div className="grid">
              {(["reference", "candidate"] as const).map((role) => (
                <ModelPicker
                  key={role}
                  title={role === "reference" ? "Reference" : "Candidate"}
                  value={pair[role]}
                  choices={choices}
                  onChange={(id) => change({ [role]: id })}
                />
              ))}
            </div>
            <div className="group">
              <button
                disabled={!valid}
                onClick={() =>
                  change({
                    reference: pair.candidate,
                    candidate: pair.reference,
                  })
                }
              >
                ⇄ Swap
              </button>
              {cand?.group && !match && (
                <button onClick={() => change({ reference: original(cand) })}>
                  Use matching base
                </button>
              )}
            </div>
            {!choices.some((x) => x.group) && (
              <p>No completed training runs in this output root.</p>
            )}
            <p>
              {valid
                ? match
                  ? "Original base selected · lineage verified at review"
                  : "Independent models · lineage checked at review"
                : "Choose two different models. Gain = candidate − reference."}
            </p>
            <button className="primary" disabled={!valid} onClick={() => go(2)}>
              Choose benchmark →
            </button>
          </>
        ) : (
          <p>
            {ref?.label ?? pair.reference} → {cand?.label ?? pair.candidate}
          </p>
        )}
      </section>
      {step === 2 && (
        <section>
          <h2>MBPP · evaluation protocol</h2>
          <div className="strategy-grid">
            <button aria-pressed={!course} onClick={() => official(false)}>
              Standard<span>Single-turn Python · paired tests</span>
            </button>
            <button
              aria-pressed={course}
              disabled={!!reason}
              onClick={() => official(true)}
            >
              Fundamentals<span>Official course script · Jobs only</span>
            </button>
          </div>
          {reason && <p>Fundamentals unavailable: {reason}</p>}
          {course ? (
            <p>
              257 problems × 3 samples per model. Course scoring and aggregate
              results only.
            </p>
          ) : (
            <>
              <div className="group">
                {["quick", "development"].map((key) => (
                  <button
                    key={key}
                    aria-pressed={profile === key}
                    onClick={() => {
                      choose(key);
                      change({});
                    }}
                  >
                    {key === "quick" ? "Quick · 8 × 1" : "Full · 257 × 3"}
                  </button>
                ))}
              </div>
              <p>
                {count} attempts per model · {pair.reuse ? count : 2 * count}{" "}
                new generations if approved.{" "}
                {profile === "quick"
                  ? "Diagnostic only."
                  : "Do not tune on these held-out results."}
              </p>
              <p>
                Fixed test split · first example shown and scored · mean
                fraction of tests passed. No agent tools or certificate score.
              </p>
              <details>
                <summary>Generation and statistics</summary>
                <div className="grid">
                  <label>
                    Seed
                    <input
                      type="number"
                      min={0}
                      value={pair.seed}
                      onChange={(e) => change({ seed: Number(e.target.value) })}
                    />
                  </label>
                  <label>
                    Temperature
                    <input
                      type="number"
                      min={0.01}
                      max={2}
                      step={0.05}
                      value={pair.temperature}
                      onChange={(e) =>
                        change({ temperature: Number(e.target.value) })
                      }
                    />
                  </label>
                  <label>
                    New token limit
                    <select
                      value={pair.max_tokens}
                      onChange={(e) =>
                        change({ max_tokens: Number(e.target.value) })
                      }
                    >
                      {[256, 512, 1024].map((n) => (
                        <option key={n}>{n}</option>
                      ))}
                    </select>
                  </label>
                </div>
                <p>
                  Single-turn v1 · top-p 0.95 · top-k 20 · thinking off. Paired
                  task bootstrap · 5,000 draws · 95% interval.
                </p>
              </details>
            </>
          )}
          <button className="primary" onClick={() => go(3)}>
            Choose compute →
          </button>
        </section>
      )}
      {step === 3 &&
        (course ? (
          training.data ? (
            <Compute
              config={training.data.recipe}
              profile={training.data.profile}
              token={token}
              open={open}
              source={training.data.id}
            />
          ) : (
            <p>{training.error?.message ?? "Reading training recipe…"}</p>
          )
        ) : (
          <section className="compute">
            <h2>
              Standard · {profile === "quick" ? "Quick" : "Full"} · {count}{" "}
              attempts per model
            </h2>
            <div className="group">
              {[false, true].map((v) => (
                <button
                  key={String(v)}
                  aria-pressed={cloud === v}
                  onClick={() => {
                    useCloud(v);
                    change({});
                  }}
                >
                  {v ? "Hugging Face Jobs" : "Local GPU"}
                </button>
              ))}
            </div>
            <p>
              Local Docker with python:3.11-slim required for isolated scoring.{" "}
              {cloud
                ? "Sync the completed job on this machine."
                : "Download both models first. No CPU fallback."}
            </p>
            <label>
              Reference reuse · exact protocol and hardware verified at review
              <select
                value={pair.reuse ?? ""}
                onChange={(e) => change({ reuse: e.target.value || null })}
              >
                <option value="">Generate both models</option>
                {rows
                  .filter(
                    (r) =>
                      r.action === "evaluation" &&
                      r.status === "succeeded" &&
                      r.protocol &&
                      r.profile === profile,
                  )
                  .map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.label} · {r.id.slice(0, 8)}
                    </option>
                  ))}
              </select>
            </label>
            {blocked ? (
              <p role="alert">
                Local weights require local compute. Choose a Hub checkpoint for
                Jobs.
              </p>
            ) : (
              <Review
                key={JSON.stringify([cloud, pair])}
                config={cfg}
                profile={profile}
                source={cand?.group ? cand.id : undefined}
                pair={pair}
                token={token}
                open={open}
              />
            )}
          </section>
        ))}
    </>
  );
}
