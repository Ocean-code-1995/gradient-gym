import { useLayoutEffect, useRef, useState } from "react";
import type { UseQueryResult } from "@tanstack/react-query";
import type { z } from "zod";

import type { Recipe, jobs } from "../../../api/client";

import { useDrafts } from "../../experiments/drafts";
import { validateBuilder } from "../../experiments/BuilderSummary";
import { runLabel } from "../identity/runNaming";
import {
  resolveStart,
  trainingSource,
  type Source,
  type EditorStart,
} from "./newRunSource";

export type Props = {
  template: Recipe;
  token: string;
  dirty: boolean;
  saving: boolean;
  history: Pick<
    UseQueryResult<z.infer<typeof jobs>>,
    "data" | "isPending" | "error" | "refetch"
  >;
  close: () => void;
  apply: (start: EditorStart) => void;
};
export const choices = [
  ["scratch", "Start from scratch", "Local defaults · Smoke"],
  ["draft", "Load saved draft", "Next save updates this draft"],
  [
    "copy",
    "Duplicate existing run",
    "Copy settings, not weights · fresh outputs",
  ],
] as const;

/** Resolve a proposed handoff only while the originating editor is mounted. */
export function useNewRun({
  template,
  token,
  history,
  dirty,
  saving,
  apply,
}: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const pending = useRef(false);
  const [busy, wait] = useState(false);
  const [kind, choose] = useState<Source["kind"]>("scratch");
  const [id, select] = useState("");
  const [override, type] = useState<string>();
  const [filter, search] = useState("");
  const [error, fail] = useState("");
  const [confirmed, confirmGroup] = useState(false);
  const [replacement, stage] = useState<EditorStart>();
  const drafts = useDrafts(kind === "draft");
  const rows = history.data ?? [];
  const copies = rows.filter((r) => trainingSource(r.action));
  const draft = drafts.data?.find((d) => d.id === id);
  const run = copies.find((r) => r.id === id);
  const original =
    kind === "draft"
      ? draft?.recipe.experiment.name
      : kind === "copy"
        ? run?.name
        : undefined;
  const name = override ?? original ?? "";
  const move = kind === "draft" && original && name.trim() !== original;
  const query = kind === "draft" ? drafts : history;
  const options =
    kind === "draft"
      ? (drafts.data ?? []).map((d) => ({
          id: d.id,
          label: [
            d.recipe.experiment.name,
            runLabel(d.recipe),
            d.profile,
            "v" + d.generation,
            d.id.slice(0, 8),
          ].join(" · "),
        }))
      : copies.map((r) => ({
          id: r.id,
          label: [r.name, r.label, r.profile, r.status, r.id.slice(0, 8)].join(
            " · ",
          ),
        }));
  const visible = options.filter((o) =>
    (o.label + " " + o.id).toLowerCase().includes(filter.toLowerCase()),
  );
  const source: Source | undefined =
    kind === "scratch"
      ? { kind }
      : kind === "draft"
        ? draft && { kind, draft }
        : run && { kind, id };
  const sourceVersion = kind === "draft" ? draft?.generation : run?.id;
  const latest = useRef(sourceVersion);
  useLayoutEffect(() => {
    latest.current = sourceVersion;
    stage(undefined);
    confirmGroup(false);
  }, [sourceVersion]);
  const blocked =
    saving ||
    busy ||
    !source ||
    !name.trim() ||
    (move && !confirmed) ||
    (kind !== "scratch" && !!query.error);
  useLayoutEffect(() => {
    const node = dialog.current;
    node?.showModal();
    node?.querySelector<HTMLInputElement>("#new-group")?.focus();
    return () => node?.close();
  }, []);
  useLayoutEffect(() => {
    if (replacement)
      dialog.current?.querySelector<HTMLButtonElement>(".keep")?.focus();
  }, [replacement]);
  function reset() {
    fail("");
    confirmGroup(false);
  }
  function switchTo(next: Source["kind"]) {
    reset();
    select("");
    search("");
    choose(next);
  }
  async function proceed() {
    if (!source || blocked || pending.current) return;
    pending.current = true;
    wait(true);
    fail("");
    const node = dialog.current;
    try {
      if (source.kind === "draft") {
        const result = await drafts.refetch({ throwOnError: true });
        if (
          !result.data?.some(
            (d) =>
              d.id === source.draft.id &&
              d.generation === source.draft.generation,
          )
        ) {
          select("");
          reset();
          throw Error("Draft changed or was removed. Choose it again.");
        }
      }
      const start = await resolveStart(source, template, name, token);
      if (!node?.open) return;
      await validateBuilder(start.recipe, start.profile, token);
      if (!node?.open) return;
      if (latest.current !== sourceVersion)
        throw Error("Source changed. Choose it again.");
      if (dirty) stage(start);
      else apply(start);
    } catch (e) {
      fail(
        e instanceof Error ? e.message : "Could not load settings. Try again.",
      );
    } finally {
      pending.current = false;
      wait(false);
    }
  }

  return {
    dialog,
    replacement,
    busy,
    name,
    reset,
    type,
    rows,
    kind,
    switchTo,
    query,
    options,
    filter,
    search,
    select,
    id,
    visible,
    move,
    confirmed,
    confirmGroup,
    original,
    error,
    blocked,
    proceed,
  };
}
