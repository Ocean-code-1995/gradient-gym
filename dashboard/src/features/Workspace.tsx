import { runLabel } from "./training/identity/runNaming";
import { useLayoutEffect, useRef, useState } from "react";
import { hashKey } from "@tanstack/react-query";
import { z } from "zod";
import { api, type jobs, type Recipe } from "../api/client";
import {
  draftSchema as schema,
  duplicateRun,
  useDrafts,
  type Draft,
} from "./experiments/drafts";
export type { Draft } from "./experiments/drafts";
type Rows = z.infer<typeof jobs>;
/** Keep unlinked records separate even if their display labels match. */
export function groups(rows: Rows) {
  const result = new Map<string, Rows>();
  for (const row of [...rows].sort((a, b) =>
    b.created.localeCompare(a.created),
  )) {
    const key = row.experiment_id || row.id;
    result.set(key, [...(result.get(key) ?? []), row]);
  }
  return [...result.entries()];
}
export function Workspace({
  rows,
  token,
  open,
  load,
}: {
  rows: Rows;
  token: string;
  open: (id: string) => void;
  load: (item: Draft) => void;
}) {
  const list = useDrafts(true);
  const [operations, show] = useState(false);
  const [error, fail] = useState("");
  return (
    <>
      <section>
        <h2>Saved drafts</h2>
        {list.error && <p role="alert">{list.error.message}</p>}
        {!list.data?.length && !list.isLoading && (
          <p>No saved drafts in this workspace.</p>
        )}
        {list.data?.map((d) => (
          <p key={d.id}>
            {d.recipe.experiment.name} ·{" "}
            {runLabel(d.recipe) ?? "Unresolved selection"} · v{d.generation}{" "}
            <button onClick={() => load(d)}>Restore</button>{" "}
            <button
              onClick={() => {
                if (confirm("Discard this saved draft?"))
                  void api("drafts?discard=true", schema, d, token)
                    .then(() => list.refetch())
                    .catch((e) => fail(String(e)));
              }}
            >
              Discard…
            </button>
          </p>
        ))}
        {error && <p role="alert">{error}</p>}
      </section>
      <label>
        <input
          type="checkbox"
          checked={operations}
          onChange={(e) => show(e.target.checked)}
        />{" "}
        Show operations
      </label>
      {groups(
        rows.filter(
          (r) =>
            operations || !["probe", "prepare", "inspect"].includes(r.action),
        ),
      ).map(([key, items]) => (
        <section key={key}>
          <h2>
            {items[0]?.name} · {key.slice(0, 8)}
          </h2>
          {items.map((r) => (
            <p key={r.id}>
              {r.label} · {r.profile} · {r.status} · {r.id.slice(0, 8)}{" "}
              <button onClick={() => open(r.id)}>Open</button>{" "}
              <button
                onClick={() =>
                  void duplicateRun(r.id, token)
                    .then(load)
                    .catch((e) => fail(String(e)))
                }
              >
                Duplicate run
              </button>
            </p>
          ))}
        </section>
      ))}
    </>
  );
}
export function DraftBar({
  item,
  save,
  config,
  profile,
  token,
  invalid,
  saving,
}: {
  item: Draft | undefined;
  save: (d: Draft) => void;
  config: Recipe;
  profile: string;
  token: string;
  invalid: boolean;
  saving?: (value: boolean) => void;
}) {
  const [message, set] = useState("");
  const [busy, wait] = useState(false);
  const [diff, show] = useState<Record<string, unknown[]>>();
  const payload = { ...item, recipe: config, profile };
  const current = hashKey([config, profile]);
  const clean =
    item &&
    item.generation > 0 &&
    current === hashKey([item.recipe, item.profile]) &&
    !invalid;
  const live = useRef(true);
  const pending = useRef(false);
  const [snapshot, capture] = useState("");
  useLayoutEffect(() => {
    live.current = true;
    return () => {
      live.current = false;
    };
  }, []);
  async function submit(compare: boolean) {
    if (pending.current || invalid) return;
    pending.current = true;
    wait(true);
    set("");
    show(undefined);
    capture(current);
    try {
      if (compare)
        show(
          await api(
            "differences",
            z.record(z.string(), z.array(z.unknown())),
            payload,
            token,
          ),
        );
      else {
        saving?.(true);
        const result = await api("drafts", schema, payload, token);
        if (live.current) save(result);
      }
    } catch (e) {
      set(String(e) + " · Retry or load the latest draft from Experiments.");
    } finally {
      if (!compare) saving?.(false);
      pending.current = false;
      wait(false);
    }
  }
  return (
    <div className="draft-actions">
      <button disabled={invalid || busy} onClick={() => void submit(false)}>
        Save draft
      </button>
      {!!config.experiment.copied_from && (
        <button disabled={invalid || busy} onClick={() => void submit(true)}>
          Review changes
        </button>
      )}
      <span role="status">
        {busy
          ? "Saving or checking…"
          : message ||
            (clean ? "Saved version " + item.generation : "Unsaved changes")}
      </span>
      {diff && snapshot === current && !invalid && (
        <table>
          <caption>Input changes · not measured performance</caption>
          <thead>
            <tr>
              <th>Setting</th>
              <th>Original</th>
              <th>Draft</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(diff).map(([key, [a, b]]) => (
              <tr key={key}>
                <th>{key}</th>
                <td>{JSON.stringify(a)}</td>
                <td>{JSON.stringify(b)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
