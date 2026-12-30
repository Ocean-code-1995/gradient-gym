import { useQuery } from "@tanstack/react-query";
import { z } from "zod";
import { api, type Recipe } from "../api/client";
export function TrainingMetadata({
  config,
  change,
}: {
  config: Recipe;
  change: (fn: (r: Recipe) => void) => void;
}) {
  const exp = config.experiment;
  return (
    <section>
      <h2>Training metadata</h2>
      <div className="grid">
        <label>
          Tags
          <input
            placeholder="baseline, sft"
            value={exp.tags.join(",")}
            onChange={(e) =>
              change((c) => (c.experiment.tags = e.target.value.split(",")))
            }
            onBlur={() =>
              change(
                (c) =>
                  (c.experiment.tags = c.experiment.tags
                    .map((x) => x.trim())
                    .filter(Boolean)),
              )
            }
          />
        </label>
        <label>
          Seed
          <input
            type="number"
            min={0}
            value={exp.seed}
            onChange={(e) =>
              change((c) => (c.experiment.seed = Number(e.target.value)))
            }
          />
        </label>
      </div>
      <p>Training seed is independent of the split and selection seeds.</p>
    </section>
  );
}
export function Storage({
  config,
  change,
}: {
  config: Recipe;
  change: (fn: (r: Recipe) => void) => void;
}) {
  return (
    <section>
      <h2>Storage</h2>
      <header>
        {(["checkpoints", "prepared_dataset"] as const).map((k) => (
          <label key={k}>
            <input
              type="checkbox"
              checked={config.artifacts.save[k]}
              onChange={(e) =>
                change((c) => (c.artifacts.save[k] = e.target.checked))
              }
            />{" "}
            {k === "checkpoints" ? "Final checkpoint" : "Prepared data"}
          </label>
        ))}
        <span>Always saved · metadata and metrics</span>
      </header>
      <p>
        Review to preview the UTC folder and available space. Raw predictions
        are not stored.
      </p>
    </section>
  );
}
/** Check recorded artifacts on demand rather than on every history refresh. */
export function Verify({ id }: { id: string }) {
  const q = useQuery({
    queryKey: ["verify", id],
    queryFn: () =>
      api("runs/" + id + "/verify", z.object({ errors: z.array(z.string()) })),
    enabled: false,
    retry: false,
  });
  return (
    <span>
      <button disabled={q.isFetching} onClick={() => void q.refetch()}>
        {q.isFetching ? "Checking…" : "Verify"}
      </button>
      <span role="status">
        {q.error
          ? "Unavailable"
          : q.data?.errors.length
            ? "Damaged: " + q.data.errors.join(", ")
            : q.data
              ? "Verified"
              : ""}
      </span>
    </span>
  );
}
