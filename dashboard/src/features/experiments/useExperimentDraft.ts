import { useRef, useState } from "react";
import YAML from "yaml";
import { api, recipe, type Recipe } from "../../api/client";
import { z } from "zod";

/**
 * Keep unvalidated YAML separate from the editable recipe. Edits invalidate
 * review and supersede pending validation; only the latest normalized response
 * can replace the draft.
 */
export function useExperimentDraft(
  initial: Recipe | undefined,
  token: string,
  invalidate: () => void,
) {
  const [draft, setDraft] = useState<Recipe>();
  const [raw, setRaw] = useState<string>();
  const [issue, setIssue] = useState("");
  const [pending, setPending] = useState(false);
  const [profile, setProfile] = useState("smoke");
  const epoch = useRef(0);
  const config = draft ?? initial;
  const cloud = config?.execution.provider === "huggingface";
  function reset() {
    epoch.current++;
    invalidate();
    setIssue("");
    setPending(false);
  }
  function choose(value: string) {
    reset();
    setProfile(value);
  }
  function apply(next: Recipe) {
    setDraft(next);
    setRaw(undefined);
    if (next.execution.provider === "huggingface" && profile === "smoke")
      setProfile("quick");
  }
  function change(edit: (r: Recipe) => void) {
    if (!config || raw !== undefined) return;
    reset();
    const next = structuredClone(config);
    edit(next);
    apply(next);
  }
  function type(text: string) {
    reset();
    setRaw(text);
  }
  async function validate() {
    if (raw === undefined) return;
    reset();
    const version = epoch.current;
    setPending(true);
    try {
      const mapping = z.record(z.string(), z.unknown()).parse(YAML.parse(raw));
      const normalized = await api(
        "check",
        recipe.extend({
          artifacts: recipe.shape.artifacts.extend({ output_dir: z.null() }),
        }),
        mapping,
        token,
      );
      if (version === epoch.current) apply(normalized);
    } catch (e) {
      if (version === epoch.current) setIssue(String(e));
    } finally {
      if (version === epoch.current) setPending(false);
    }
  }
  function discard() {
    reset();
    setRaw(undefined);
  }
  return {
    load: (next: Recipe, mode: string) => {
      reset();
      apply(next);
      setProfile(mode);
    },
    config,
    profile,
    cloud,
    choose,
    change,
    type,
    validate,
    discard,
    issue,
    pending,
    invalid: raw !== undefined,
    dirty: !!draft || raw !== undefined || profile !== "smoke",
    yaml: raw ?? YAML.stringify(config),
    generation: epoch.current,
  };
}
