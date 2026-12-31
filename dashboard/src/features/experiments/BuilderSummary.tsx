import { z } from "zod";
import { useQuery } from "@tanstack/react-query";
import { api, type Recipe, rootID } from "../../api/client";
import { effectiveProfile, profileSummary } from "../../profiles";
import { adapter } from "../training/strategies/lora/contract";
import { saved } from "../useEditor";
const issue = z.object({
  field: z.string(),
  code: z.string(),
  reason: z.string(),
  remedy: z.string(),
});
const contract = z.object({
  version: z.literal(2),
  diagnostics: z
    .object({
      version: z.literal(1),
      enabled: z.array(z.string()),
      steps: z.number().nullable(),
      captures: z.number().nullable().optional(),
    })
    .optional(),
  models: z.array(z.string()),
  deviations: z.array(z.string()),
  pending: z.array(z.string()),
  issues: z
    .object({
      training: z.array(issue),
      evaluation: z.array(issue),
      probe: z.array(issue),
    })
    .nullable(),
  choices: z.array(z.string()),
  schedule: effectiveProfile,
  batch: z.number(),
});

/** Validate a proposed editor state without acquiring resources. */
export function validateBuilder(
  config: Recipe,
  profile: string,
  token: string,
) {
  return api(
    "builder?profile=" + encodeURIComponent(profile),
    contract,
    config,
    token,
  );
}
export function useBuilder(
  config: Recipe,
  profile: string,
  token: string,
  enabled: boolean,
) {
  return useQuery({
    enabled,
    queryKey: ["builder", rootID, profile, config],
    queryFn: () => validateBuilder(config, profile, token),
    retry: false,
  });
}
/** Show effective settings without a cost quote or dispatch. */
export function BuilderSummary({
  go,
  config,
  preview,
}: {
  go: (step: "Data" | "Model" | "Training" | "Compute") => void;
  config: Recipe;
  preview: ReturnType<typeof useBuilder>;
}) {
  const selected = saved.safeParse(config.training.selection).data;
  return (
    <section className="draft-summary">
      <header>
        <h2>Training draft</h2>
        <small>No job submitted</small>
      </header>
      <p>
        {config.model.name} ·{" "}
        {String(config.model.revision ?? "main").slice(0, 12)} ·{" "}
        {selected
          ? String(selected.policy.strategy) +
            " · " +
            selected.trainable.toLocaleString() +
            " trainable · " +
            ((100 * selected.trainable) / selected.total).toFixed(1) +
            "%"
          : adapter.safeParse(config.training.selection).success
            ? "LoRA adapters"
            : "Full weights"}
      </p>
      <details
        open={
          !!preview.data?.issues?.training.length ||
          typeof window.matchMedia !== "function" ||
          !window.matchMedia("(max-width:740px)").matches
        }
        className="summary-more"
      >
        <summary>Schedule and compatibility</summary>{" "}
        {preview.data && (
          <>
            <p>
              {preview.data.choices.join(", ")} · Effective batch{" "}
              {preview.data.batch}
            </p>
            {preview.data.issues && (
              <>
                {preview.data.issues.training.length === 0 && (
                  <p role="status">
                    Worker supports training · pending checks:{" "}
                    {preview.data.pending.join(", ")}
                  </p>
                )}
                {preview.data.issues.training.map((i) => (
                  <p role="alert" key={i.code}>
                    {i.field}: {i.reason} {i.remedy}{" "}
                    <button
                      onClick={() =>
                        go(
                          i.field.startsWith("data")
                            ? "Data"
                            : i.field.startsWith("model") ||
                                i.field.includes("selection")
                              ? "Model"
                              : i.field.startsWith("training")
                                ? "Training"
                                : "Compute",
                        )
                      }
                    >
                      Edit {i.field}
                    </button>
                  </p>
                ))}
                {preview.data.issues.evaluation.length > 0 && (
                  <p>
                    Course evaluation unavailable ·{" "}
                    {preview.data.issues.evaluation
                      .map((i) => i.reason)
                      .join(" ")}
                  </p>
                )}
              </>
            )}
            <p>{profileSummary(preview.data.schedule, "training")}</p>
          </>
        )}
      </details>
      {preview.error && (
        <p role="alert">Check configuration: {preview.error.message}</p>
      )}
      <details>
        <summary>Why are method and objective fixed?</summary>Only supervised
        fine-tuning with assistant-only negative log likelihood is registered.
        Spectrum chooses trainable weights. DPO and GRPO are unavailable.
      </details>
      {selected && (
        <details>
          <summary>Inspect selection · {selected.id.slice(0, 8)}</summary>
          <pre>{selected.names.join("\n")}</pre>
        </details>
      )}
    </section>
  );
}
