import { useState } from "react";
import { useQuery, useMutation } from "@tanstack/react-query";
import { z } from "zod";
import { api, rootID, recipe, type Recipe, type jobs } from "../../api/client";
import { InfoHint } from "../../ui/InfoHint";
import { adapter } from "../training/strategies/lora/contract";
import { saved } from "../useEditor";
const refs = z.array(
  z.object({ name: z.string(), revision: z.string(), hidden: z.boolean() }),
);
type Props = {
  config: Recipe;
  rows: z.infer<typeof jobs>;
  token: string;
  models: string[];
  change: (edit: (c: Recipe) => void) => void;
  load: (r: Recipe) => void;
  open: (key: string) => void;
};
/** List available sources lazily; verify parent evidence before loading a child. */
export function StartingWeights({
  config,
  rows,
  token,
  models,
  change,
  load,
  open,
}: Props) {
  const [filter, search] = useState("");
  const [expanded, toggle] = useState(false);
  const list = useQuery({
    queryKey: ["weightSources", rootID],
    queryFn: () => api("models", refs),
    enabled: expanded,
    retry: false,
  });
  const verify = useMutation({
    mutationFn: (key: string) => api("continue/" + key, recipe, {}, token),
    onSuccess: (r) => {
      if (
        confirm(
          "Replace this draft with a local full SFT run from the verified checkpoint?",
        )
      )
        load(r);
    },
  });
  const sources = new Map<string, boolean>();
  for (const name of models) sources.set(name + "@main", false);
  for (const m of list.data ?? [])
    if (!m.hidden && models.includes(m.name))
      sources.set(m.name + "@" + m.revision, true);
  const matches = (s: string) => s.toLowerCase().includes(filter.toLowerCase());
  const blocked = config.execution.provider !== "local";
  return (
    <details onToggle={(e) => toggle(e.currentTarget.open)}>
      <summary>
        Starting weights · {config.model.name} ·{" "}
        {String(config.model.revision ?? "main").slice(0, 12)}
      </summary>
      <p>
        Pin a revision for selective training. <InfoHint topic="weights" />
      </p>
      <label>
        Search models and checkpoints
        <input
          type="search"
          value={filter}
          onChange={(e) => search(e.target.value)}
        />
      </label>
      <button onClick={() => void list.refetch()}>Refresh models</button>
      {list.isFetching && <p role="status">Checking local models…</p>}
      {list.error && (
        <p role="alert">Local inventory unavailable. Retry refresh.</p>
      )}
      <h3>Base models</h3>
      {[...sources]
        .filter(([id]) => matches(id))
        .map(([id, local]) => {
          const [name = "", revision = "main"] = id.split("@");
          return (
            <p key={id}>
              <button
                onClick={() => {
                  if (
                    name === config.model.name &&
                    revision === (config.model.revision ?? "main") &&
                    !config.model.parent
                  )
                    return;
                  if (
                    (config.model.parent ||
                      adapter.safeParse(config.training.selection).success ||
                      saved.safeParse(config.training.selection).success) &&
                    !confirm(
                      "Change weights and switch to full SFT? Your saved selection stays available. Cancel to keep this draft.",
                    )
                  )
                    return;
                  change((c) => {
                    c.model = { ...c.model, name, revision };
                    delete c.model.parent;
                    c.training.selection = { strategy: "full" };
                  });
                }}
              >
                {name} · {revision.slice(0, 10)}
              </button>{" "}
              {local ? "Downloaded" : "Hub"}
            </p>
          );
        })}
      <button onClick={() => open("models")}>Open model library</button>
      <h3>Trained checkpoints</h3>
      <p>
        Local full SFT only. Download private weights from the run before
        continuing.
      </p>
      {rows
        .filter(
          (r) =>
            r.status === "succeeded" &&
            (r.candidate || r.action === "training") &&
            matches([r.label, r.checkpoint_name, r.id].join(" ")),
        )
        .map((r) => (
          <p key={r.id}>
            <button
              disabled={blocked || verify.isPending}
              onClick={() => verify.mutate(r.id)}
            >
              {r.checkpoint_name || r.label} · {r.id.slice(0, 8)}
            </button>{" "}
            <button onClick={() => open(r.id)}>Open run</button>
          </p>
        ))}
      {verify.error && <p role="alert">{verify.error.message}</p>}
    </details>
  );
}
