import { useMutation } from "@tanstack/react-query";
import { api, recipe, type Recipe, jobs } from "../api/client";
import type { z } from "zod";

export function Checkpoints({
  rows,
  token,
  open,
  load,
}: {
  rows: z.infer<typeof jobs>;
  token: string;
  open: (id: string) => void;
  load: (r: Recipe) => void;
}) {
  const verify = useMutation({
    mutationFn: (id: string) => api("continue/" + id, recipe, {}, token),
    onSuccess: load,
  });
  return (
    <section>
      <h2>Checkpoints</h2>
      <p>
        Continue with a new local full SFT optimizer. Download private weights
        from the original run first.
      </p>
      {verify.error && <p role="alert">{verify.error.message}</p>}
      {rows
        .filter(
          (r) =>
            r.status === "succeeded" &&
            (r.candidate || r.action === "training"),
        )
        .map((r) => (
          <section key={r.id}>
            <h3>
              {r.model_label || r.checkpoint_name || r.label} ·{" "}
              {r.id.slice(0, 8)}
            </h3>
            <p>
              {r.checkpoint_name} · {r.name} · {r.candidate ? "Local" : "Hub"}{" "}
              {r.training_parent && " · from " + r.training_parent.slice(0, 8)}
            </p>
            {r.profile !== "smoke" && (
              <button onClick={() => open("evaluation/" + r.id)}>
                Evaluate model →
              </button>
            )}
            <button onClick={() => open(r.id)}>
              Open run · evaluation and export
            </button>
            <button
              disabled={verify.isPending}
              onClick={() => verify.mutate(r.id)}
            >
              Continue training
            </button>
            <button onClick={() => open("explorer")}>Compare</button>
          </section>
        ))}
    </section>
  );
}
