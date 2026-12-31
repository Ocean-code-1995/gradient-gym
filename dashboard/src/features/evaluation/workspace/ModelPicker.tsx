import { z } from "zod";
import { useState } from "react";
const s = z.string();
export const model = z.object({
  id: s,
  label: s,
  model: s,
  base: s.nullish(),
  revision: s,
  location: s,
  group: s.optional(),
  run: s.optional(),
  date: s.optional(),
  profile: s.optional(),
  parameters: z.number().optional(),
  trained: z.number().nullish(),
  course_blocker: s.optional(),
});
export type Model = z.infer<typeof model>;
export const design = z.object({
  previews: z.boolean().optional(),
  reference: model,
  candidate: model,
  classification: s,
  reuse: s.nullable(),
  device: s,
  protocol: z.object({
    ids: z.array(z.number()),
    attempts: z.number(),
    hardware: s,
    seed: z.number(),
    generation: z.record(s, z.unknown()),
    dataset_revision: s,
  }),
});
export type Pair = {
  previews?: boolean;
  reference: string;
  candidate: string;
  reuse: string | null;
  temperature: number;
  max_tokens: number;
  seed: number;
};
export function original(m?: Model) {
  return m?.base ? m.model + "@" + m.base : "";
}
/** Keep checkpoint provenance visible even when a filter hides other options. */
export function ModelPicker({
  title,
  value,
  choices,
  onChange,
}: {
  title: string;
  value: string;
  choices: Model[];
  onChange: (id: string) => void;
}) {
  const [query, filter] = useState("");
  const m = choices.find((x) => x.id === value);
  return (
    <div>
      <h3>{title}</h3>
      <label>
        Search {title.toLowerCase()} or enter public Hub ID
        <input
          type="search"
          value={query}
          onChange={(e) => filter(e.target.value)}
          placeholder="Model, experiment, run ID…"
        />
      </label>
      <label>
        {title} model
        <select value={value} onChange={(e) => onChange(e.target.value)}>
          <option value="">Choose a model</option>
          {!m && value && <option value={value}>{value}</option>}
          {["Public Hub", "Private Hub", "Local"].map((loc) => (
            <optgroup key={loc} label={loc}>
              {choices
                .filter(
                  (x) =>
                    x.location === loc &&
                    (x.id === value ||
                      [x.label, x.group, x.run, x.id]
                        .join(" ")
                        .toLowerCase()
                        .includes(query.toLowerCase())),
                )
                .map((x) => (
                  <option value={x.id} key={x.id}>
                    {x.label} ·{" "}
                    {x.group ? x.id.slice(0, 8) : x.revision.slice(0, 8)}
                  </option>
                ))}
            </optgroup>
          ))}
        </select>
      </label>
      {query.includes("/") && (
        <button
          onClick={() => {
            onChange(query.trim());
            filter("");
          }}
        >
          Use public ID
        </button>
      )}
      {m ? (
        <>
          <strong>{m.label}</strong>
          <p>
            {m.location} · {m.revision.slice(0, 12)}
          </p>
          {m.group && (
            <p>
              {m.group} / {m.run} · {m.date} · {m.id.slice(0, 8)}
            </p>
          )}
          {m.trained && m.parameters ? (
            <p>
              {m.trained.toLocaleString()} of {m.parameters.toLocaleString()}{" "}
              trained ({((100 * m.trained) / m.parameters).toFixed(1)}%)
            </p>
          ) : null}
        </>
      ) : (
        value && <p>{value} · Public Qwen3 required; checked at review</p>
      )}
    </div>
  );
}
