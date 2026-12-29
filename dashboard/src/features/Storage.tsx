import { useQuery } from "@tanstack/react-query";
import { z } from "zod";
import { api, type Recipe } from "../api/client";
import { InfoHint } from "../ui/InfoHint";
import { jobs } from "../api/client";
import { saved } from "./useEditor";
export function Identity({
  config,
  change,
}: {
  config: Recipe;
  change: (fn: (r: Recipe) => void) => void;
}) {
  const exp = config.experiment;
  const history = useQuery({
    queryKey: ["jobs"],
    queryFn: () => api("runs", jobs),
  });
  const mask = saved.safeParse(config.training.selection).data;
  const suggestion =
    "SFT · " +
    (mask
      ? String(mask.policy.strategy) +
        (mask.policy.top_percent ? " " + mask.policy.top_percent + "%" : "")
      : "Full") +
    " · Seed " +
    exp.seed;
  return (
    <section>
      <h2>
        Experiment identity <InfoHint topic="storage" />
      </h2>
      <div className="grid">
        <label>
          Experiment
          <input
            list="groups"
            required
            value={exp.name}
            onChange={(e) =>
              change((c) => (c.experiment.name = e.target.value))
            }
          />
        </label>
        <label>
          Run name
          <input
            placeholder="Defaults to action"
            value={exp.run_name ?? ""}
            onChange={(e) =>
              change((c) => (c.experiment.run_name = e.target.value || null))
            }
          />
        </label>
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
      <datalist id="groups">
        {[...new Set(history.data?.map((r) => r.name))].map((name) => (
          <option value={name} key={name} />
        ))}
      </datalist>
      <p>
        Choose a group or type a new name. Training seed is independent of split
        and selection seeds.
      </p>
      <button
        onClick={() => change((c) => (c.experiment.run_name = suggestion))}
      >
        Use suggestion: {suggestion}
      </button>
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
