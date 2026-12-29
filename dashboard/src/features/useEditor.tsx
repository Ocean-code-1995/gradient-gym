import { useState } from "react";
import { useQuery, useMutation } from "@tanstack/react-query";
import { z } from "zod";
import { api, rootID } from "../api/client";

export type Cell = {
  name: string;
  family: string | null;
  block: number | null;
};
export const saved = z.object({
  id: z.string(),
  names: z.array(z.string()),
  mask: z.string(),
  trainable: z.number(),
  total: z.number(),
  policy: z.record(z.string(), z.unknown()),
  model: z.string(),
  revision: z.string(),
  shapes: z.record(z.string(), z.array(z.number())),
});
export type Saved = z.infer<typeof saved>;
export function toggleGroup(names: string[], cells: Cell[]) {
  const next = new Set(names);
  const remove = cells.every((x) => next.has(x.name));
  for (const { name } of cells)
    if (remove) next.delete(name);
    else next.add(name);
  return [...next].sort();
}
export function useEditor(
  id: string,
  token: string,
  rows: Cell[],
  percent: number,
  embed: boolean,
  promote: (s: Saved) => void,
  copy?: { s: Saved; match: boolean },
) {
  const [preset, set] = useState(
    copy?.match ? "random" : copy ? "copy" : "spectrum",
  );
  const [start, from] = useState(0);
  const [end, to] = useState(Math.max(...rows.map((r) => Number(r.block))));
  const [history, record] = useState<string[][]>([]);
  const [index, move] = useState(-1);
  const [editing, enable] = useState(false);
  const [seed, change] = useState(42);
  const [target, match] = useState(copy?.s.id ?? "");
  const [name, label] = useState(""),
    [description, describe] = useState(""),
    [control, generate] = useState(false);
  const [paired, notify] = useState("");
  const [savedId, remember] = useState("");
  const rule = {
    analysis_id: id,
    strategy: preset === "copy" ? "custom" : preset,
    ...(preset === "copy"
      ? { based_on: copy?.s.id, include: [], exclude: [] }
      : preset === "random"
        ? { seed, match_selection_id: target }
        : {
            include_embeddings_and_head: embed,
            ...(preset === "spectrum"
              ? { top_percent: percent }
              : {
                  start_block: start,
                  end_block: end,
                  module_families: [...new Set(rows.map((r) => r.family))],
                }),
          }),
  };
  const base = useQuery({
    queryKey: ["baseMask", rootID, rule],
    queryFn: () => api("selections", saved, rule, token),
    retry: false,
  });
  const initial = base.data?.names ?? [];
  const names = history[index] ?? initial;
  const include = names.filter((n) => !initial.includes(n));
  const exclude = initial.filter((n) => !names.includes(n));
  const dirty = include.length + exclude.length > 0;
  const custom = {
    strategy: "custom",
    analysis_id: id,
    based_on: base.data?.id,
    include,
    exclude,
  };
  const save = useMutation({
    mutationFn: async (advance: boolean) => {
      const title =
        name.trim() ||
        prompt(
          "Name this selection before saving",
          preset + " · " + percent + "%",
        )?.trim();
      if (!title) return;
      notify("");
      const parent = await api("selections?persist=true", saved, rule, token);
      if (parent.id !== base.data?.id) throw Error("Recommendation changed");
      const result = dirty
        ? await api("selections?persist=true", saved, custom, token)
        : parent;
      await api(
        "selections/" + result.id,
        saved,
        { name: title, description },
        token,
      );
      remember(result.id);
      if (control && preset !== "random") {
        const other = await api(
          "selections?persist=true",
          saved,
          {
            strategy: "random",
            analysis_id: id,
            match_selection_id: result.id,
            seed,
          },
          token,
        );
        await api(
          "selections/" + other.id,
          saved,
          { name: ("Random · " + title + " · Seed " + seed).slice(0, 120) },
          token,
        );
        notify(
          other.mask === result.mask
            ? "Identical control — choose another seed"
            : "Control saved · " +
                other.names.filter((n) => result.names.includes(n)).length +
                " shared tensors",
        );
      }
      if (advance) promote(result);
      return result;
    },
  });
  function reset() {
    record([]);
    move(-1);
    remember("");
    save.reset();
  }
  function update(fn: () => void) {
    if (
      save.isPending ||
      (dirty &&
        !confirm(
          "Reset unsaved overrides and apply? Cancel to save the current version first.",
        ))
    )
      return;
    reset();
    fn();
  }
  function toggle(group: Cell[]) {
    if (!editing || !base.data || save.isPending) return;
    record([...history.slice(0, index + 1), toggleGroup(names, group)]);
    move(index + 1);
    remember("");
    save.reset();
  }
  const controls = (
    <>
      <fieldset disabled={save.isPending}>
        <legend>Selection · {dirty ? "Custom from " + preset : preset}</legend>
        <select
          aria-label="Selection strategy"
          value={preset}
          onChange={(e) => update(() => set(e.target.value))}
        >
          {copy && <option value="copy">Saved copy</option>}
          <option value="spectrum">Spectrum</option>
          <option value="block_range">Block range</option>
          <option value="random">Matched random</option>
        </select>
        {preset === "block_range" && (
          <>
            {" "}
            From{" "}
            <input
              type="number"
              value={start}
              onChange={(e) => update(() => from(+e.target.value))}
            />{" "}
            To{" "}
            <input
              type="number"
              value={end}
              onChange={(e) => update(() => to(+e.target.value))}
            />
          </>
        )}
        {preset === "random" && (
          <>
            {" "}
            Match selection ID{" "}
            <input
              value={target}
              onChange={(e) => update(() => match(e.target.value))}
            />{" "}
            Seed{" "}
            <input
              type="number"
              value={seed}
              onChange={(e) => update(() => change(+e.target.value))}
            />
          </>
        )}
        <label>
          <input
            type="checkbox"
            checked={editing}
            onChange={(e) => enable(e.target.checked)}
          />{" "}
          Edit matrices
        </label>
        {editing && (
          <>
            <button
              onClick={() =>
                toggle(rows.filter((r) => r.name.includes(".self_attn.")))
              }
            >
              Attention
            </button>
            <button
              onClick={() =>
                toggle(rows.filter((r) => r.name.includes(".mlp.")))
              }
            >
              MLP
            </button>
            <button
              disabled={index < 0}
              onClick={() => {
                move(index - 1);
                save.reset();
                remember("");
              }}
            >
              Undo
            </button>
            <button
              disabled={index >= history.length - 1}
              onClick={() => {
                move(index + 1);
                save.reset();
                remember("");
              }}
            >
              Redo
            </button>
            <button onClick={reset}>Reset to preset</button> +{include.length} /
            −{exclude.length}
          </>
        )}
        <button
          className="primary"
          disabled={!base.data || !rows.some((r) => names.includes(r.name))}
          onClick={() => save.mutate(false)}
        >
          Save selection
        </button>
        <label>
          Selection name
          <input
            value={name}
            maxLength={120}
            onChange={(e) => label(e.target.value)}
          />
        </label>
        <label>
          Description
          <input
            value={description}
            maxLength={500}
            onChange={(e) => describe(e.target.value)}
          />
        </label>
        {preset !== "random" && (
          <>
            <label>
              <input
                type="checkbox"
                checked={control}
                onChange={(e) => generate(e.target.checked)}
              />{" "}
              Also generate matched random control
            </label>
            {control && (
              <label>
                Control seed
                <input
                  type="number"
                  min="0"
                  value={seed}
                  onChange={(e) => change(+e.target.value)}
                />
              </label>
            )}
          </>
        )}
        <button
          disabled={!base.data || !rows.some((r) => names.includes(r.name))}
          onClick={() => save.mutate(true)}
        >
          Promote to training →
        </button>
        <small> Opens a draft only. No job starts.</small>
        <p role="status">{paired}</p>
        {savedId && (
          <>
            <p style={{ overflowWrap: "anywhere" }}>Saved {savedId}</p>
            <button
              onClick={() => {
                reset();
                match(savedId);
                set("random");
              }}
            >
              Match random control
            </button>
          </>
        )}
      </fieldset>
      {(save.error || base.error) && (
        <p role="alert">{(save.error || base.error)?.message}</p>
      )}
    </>
  );
  return {
    controls,
    toggle,
    editing,
    update,
    preset,
    names,
    initial,
    include,
    exclude,
    ready: !!base.data,
    pending: save.isPending,
    saved: save.data,
  };
}
