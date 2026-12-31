import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api, endpoint, rootID, type Run } from "../../api/client";
import { analysis, type Report } from "./evidenceSchema";
import { EvidencePanels } from "./EvidencePanels";

export function Controls({
  r,
  submit,
  busy,
}: {
  r: Report;
  submit: (cfg: Report["settings"], save: boolean) => void;
  busy: boolean;
}) {
  const cfg = r.settings;
  const [dirty, change] = useState(false);
  return (
    <form
      onChange={() => change(true)}
      onSubmit={(e) => {
        e.preventDefault();
        const fields = new FormData(e.currentTarget);
        const val = (name: string) => Number(fields.get(name));
        const next = {
          ...cfg,
          minimum_effect_pp: val("threshold"),
          significance_level: val("alpha"),
          sign_test: { ...cfg.sign_test, enabled: fields.has("sign") },
        };
        if (r.source === "task-level") {
          next.seed = val("seed");
          next.bootstrap = {
            enabled: fields.has("bootstrap"),
            confidence_level: val("confidence"),
            n_resamples: val("draws"),
          };
          next.permutation_test = {
            enabled: fields.has("permutation"),
            n_permutations: val("swaps"),
          };
          next.subsampling = {
            ...cfg.subsampling,
            enabled: fields.has("subsets"),
            n_resamples: val("samples"),
          };
        }
        submit(next, false);
      }}
    >
      <fieldset disabled={busy} className="ev-controls">
        <legend>Exploratory settings · no inference</legend>
        <label>
          Minimum gain (pp)
          <input
            type="number"
            name="threshold"
            required
            min="0"
            max="100"
            step="any"
            defaultValue={cfg.minimum_effect_pp}
          />
        </label>
        <label>
          Test α
          <input
            type="number"
            name="alpha"
            required
            min="0.000001"
            max="0.999999"
            step="any"
            defaultValue={cfg.significance_level}
          />
        </label>
        <label>
          Sign test
          <input
            type="checkbox"
            name="sign"
            defaultChecked={cfg.sign_test.enabled}
          />
        </label>
        {r.source === "task-level" && (
          <>
            <label>
              Seed
              <input
                name="seed"
                type="number"
                required
                min="0"
                max="4294967295"
                defaultValue={cfg.seed}
              />
            </label>
            <label>
              Confidence
              <input
                name="confidence"
                type="number"
                required
                min=".8"
                max=".99"
                step="any"
                defaultValue={cfg.bootstrap.confidence_level}
              />
            </label>
            {(
              [
                [
                  "bootstrap",
                  "Bootstrap",
                  "draws",
                  cfg.bootstrap.enabled,
                  cfg.bootstrap.n_resamples,
                ],
                [
                  "permutation",
                  "Permutation",
                  "swaps",
                  cfg.permutation_test.enabled,
                  cfg.permutation_test.n_permutations,
                ],
                [
                  "subsets",
                  "Subsets",
                  "samples",
                  cfg.subsampling.enabled,
                  cfg.subsampling.n_resamples,
                ],
              ] as const
            ).map(([name, label, key, enabled, count]) => (
              <div key={name}>
                <label>
                  {label}
                  <input name={name} type="checkbox" defaultChecked={enabled} />
                </label>
                <label>
                  {label} draws
                  <input
                    name={key}
                    type="number"
                    required
                    min="1000"
                    max="20000"
                    defaultValue={count}
                  />
                </label>
              </div>
            ))}
          </>
        )}
        <button type="submit">Preview changes</button>
        <button
          type="button"
          disabled={dirty}
          onClick={() => submit(cfg, true)}
        >
          Save new analysis
        </button>
      </fieldset>
      {dirty && (
        <p>
          Preview changes before saving. Results and export still reflect the
          previous settings.
        </p>
      )}
    </form>
  );
}

/** Preview from verified artifacts. Only explicit saves create a new analysis. */
export function Analysis({
  id,
  token,
  run,
}: {
  id: string;
  token: string;
  run?: Run;
}) {
  const [tab, view] = useState("Overview");
  const url = "runs/" + id + "/analysis";
  const initial = useQuery({
    queryKey: ["statistics", rootID, id],
    queryFn: () => api(url, analysis, null, token),
    retry: false,
    staleTime: Infinity,
  });
  const [updated, set] = useState<Report>();
  const [revision, refresh] = useState(0);
  const action = useMutation({
    mutationFn: ({ cfg, save }: { cfg: Report["settings"]; save: boolean }) =>
      api(
        url + (save ? "?persist=true" : ""),
        analysis,
        { statistics: cfg },
        token,
      ),
    onSuccess: (data) => {
      set(data);
      refresh((n) => n + 1);
    },
    retry: false,
  });
  const r = updated ?? initial.data;
  return (
    <>
      <section>
        <header>
          <h2>Evaluation analysis</h2>
          <a href={endpoint("runs/" + id + "/report")}>Original report</a>
          {r && (
            <a
              download={id + "-analysis.md"}
              href={
                "data:text/markdown;charset=utf-8," +
                encodeURIComponent(r.markdown)
              }
            >
              Export Markdown
            </a>
          )}
        </header>
        <div className="group" style={{ flexWrap: "wrap" }}>
          {[
            "Overview",
            "Statistics",
            "Tasks",
            "Reliability",
            "Configuration",
          ].map((name) => (
            <button
              aria-pressed={tab === name}
              onClick={() => view(name)}
              key={name}
            >
              {name}
            </button>
          ))}
        </div>
        {tab === "Configuration" && run && (
          <pre>{JSON.stringify(run.design ?? run.recipe, null, 2)}</pre>
        )}
        {initial.isPending && <p role="status">Verifying saved evaluation…</p>}
        {initial.error && (
          <p role="alert">
            {initial.error.message}{" "}
            <button onClick={() => void initial.refetch()}>
              Retry preview
            </button>
          </p>
        )}
        {r && (
          <details>
            <summary>Statistical settings &amp; save</summary>
            <Controls
              key={revision}
              r={r}
              busy={action.isPending}
              submit={(cfg, save) => action.mutate({ cfg, save })}
            />
          </details>
        )}
        {action.error && <p role="alert">{action.error.message}</p>}
        {r?.path && <p role="status">Saved: {r.path}</p>}
      </section>
      {r && <EvidencePanels tab={tab} token={token} r={r} />}
    </>
  );
}
