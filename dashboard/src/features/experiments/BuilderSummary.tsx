import { z } from "zod";
import { useQuery } from "@tanstack/react-query";
import { api, type Recipe, rootID } from "../../api/client";
import { effectiveProfile, profileSummary } from "../../profiles";
import { saved } from "../useEditor";
const contract = z.object({
  version: z.literal(1),
  choices: z.array(z.string()),
  schedule: effectiveProfile,
  batch: z.number(),
});

/** Show effective settings without a cost quote or dispatch. */
export function BuilderSummary({
  config,
  token,
  profile,
}: {
  config: Recipe;
  token: string;
  profile: string;
}) {
  const selected = saved.safeParse(config.training.selection).data;
  const preview = useQuery({
    queryKey: ["builder", rootID, profile, config],
    queryFn: () => api("builder?profile=" + profile, contract, config, token),
    retry: false,
  });
  return (
    <section>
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
          : "Full weights"}
      </p>
      {preview.data && (
        <>
          <p>
            {preview.data.choices.join(", ")} · Effective batch{" "}
            {preview.data.batch}
          </p>
          <p>{profileSummary(preview.data.schedule, "training")}</p>
        </>
      )}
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
