import { useState, useRef, useEffect } from "react";
import { useQuery, useMutation } from "@tanstack/react-query";
import { z } from "zod";
import { api, rootID, type jobs } from "../../api/client";
import { model, type Model } from "../evaluation/workspace/ModelPicker";
import type { Report } from "../evaluation/evidenceSchema";
import { CompareRuns } from "./CompareRuns";
import { comparison, views, type Options } from "./comparison";
import { ComparisonTabs } from "./ComparisonTabs";
import { Overview, Training } from "./Training";
import { Tasks } from "./Tasks";
import { Statistics } from "./Statistics";
import { Resources, Configuration } from "./Resources";
import "./comparison.css";

type Props = {
  token: string;
  params: URLSearchParams;
  open: (id: string) => void;
  rows: z.infer<typeof jobs>;
};
function label(m: Model) {
  return [m.label, m.profile, (m.group ? m.id : m.revision).slice(0, 8)]
    .filter(Boolean)
    .join(" · ");
}
/** Keep the ordered identities in the URL, never checkpoint paths or credentials. */
export function CompareWorkspace(props: Props) {
  const { params, token, rows } = props;
  const catalog = useQuery({
    queryKey: ["compare-models", rootID],
    queryFn: () => api("benchmark/models", z.array(model)),
    retry: false,
  });
  const choices = catalog.data?.filter((m) => m.revision !== "main") ?? [];
  const r = params.get("r") ?? "",
    c = params.get("c") ?? "",
    evaluation = params.get("e") ?? "";
  function change(a: string, b: string, e = "") {
    const query = new URLSearchParams({ r: a, c: b });
    if (e) query.set("e", e);
    query.set("view", params.get("view") ?? "overview");
    location.hash = "compare?" + query;
  }
  return (
    <div className="cmp">
      <section className="cmp-picker" id="pair">
        <div className="cmp-cols">
          {[r, c].map((id, i) => (
            <label key={i}>
              <strong className={i ? "cand" : "ref"}>
                {i ? "◆ Candidate" : "● Reference"}
              </strong>
              <select
                value={id}
                onChange={(e) =>
                  i ? change(r, e.target.value) : change(e.target.value, c)
                }
              >
                <option value="">Choose a pinned model…</option>
                {id && !choices.some((m) => m.id === id) && (
                  <option value={id}>Unavailable checkpoint</option>
                )}
                {choices.map((m) => (
                  <option
                    key={m.id}
                    value={m.id}
                    disabled={m.id === (i ? r : c)}
                  >
                    {label(m)}
                  </option>
                ))}
              </select>
            </label>
          ))}
        </div>
        <button onClick={() => change(c, r, evaluation)} disabled={!r || !c}>
          ⇄ Swap
        </button>
        {catalog.error ? (
          <span role="alert">Cannot read saved checkpoints.</span>
        ) : catalog.isPending ? (
          "Reading saved models…"
        ) : (
          " Saved checkpoints only · no compute"
        )}
      </section>
      {r &&
      c &&
      choices.some((m) => m.id === r) &&
      choices.some((m) => m.id === c) ? (
        <Selected
          {...props}
          key={JSON.stringify([rootID, r, c])}
          reference={r}
          candidate={c}
          evaluation={evaluation}
          labels={choicesFor([r, c], choices)}
        />
      ) : (
        <p>Select two different models to compare saved runs.</p>
      )}
      <CompareRuns rows={rows} token={token} />
    </div>
  );
}
function choicesFor(ids: string[], models: Model[]) {
  return ids
    .map((id) => models.find((m) => m.id === id))
    .map((m) => (m ? label(m) : "—"));
}
type SelectionProps = Props & {
  reference: string;
  candidate: string;
  evaluation: string;
  labels: string[];
};

/** A unique automatic match and its canonical history entry are the same view. */
function Selected(props: SelectionProps) {
  const automatic = useRef("");
  const id = props.evaluation === automatic.current ? "" : props.evaluation;
  return (
    <EvidenceView {...props} key={id} evaluation={id} automatic={automatic} />
  );
}
function EvidenceView({
  params,
  token,
  open,
  reference,
  candidate,
  evaluation,
  labels,
  automatic,
}: SelectionProps & { automatic: React.RefObject<string> }) {
  const tab =
    views.find((v) => v.toLowerCase() === params.get("view")) ?? "Overview";
  const [options, update] = useState<Options>({});
  const head = useRef<HTMLDivElement>(null);
  const body = { reference, candidate, evaluation: evaluation || null };
  const query = useQuery({
    queryKey: ["comparison", rootID, body],
    queryFn: () => api("comparisons/resolve", comparison, body, token),
    retry: false,
    gcTime: 0,
    staleTime: 0,
    refetchOnWindowFocus: false,
  });
  const [preview, remember] = useState<ReturnType<typeof comparison.parse>>();
  const edit = useMutation({
    onSuccess: remember,
    mutationFn: ({
      statistics,
      save,
    }: {
      statistics: Report["settings"];
      save: boolean;
    }) =>
      api(
        "comparisons/resolve" + (save ? "?persist=true" : ""),
        comparison,
        { ...body, evaluation: query.data?.report?.evaluation_id, statistics },
        token,
      ),
  });
  const data = preview ?? query.data;
  const resolved = data?.report?.evaluation_id;
  useEffect(() => {
    if (resolved && !evaluation && !query.isFetching) {
      const current = new URLSearchParams(location.hash.split("?")[1]);
      if (
        current.get("r") === reference &&
        current.get("c") === candidate &&
        !current.has("e")
      ) {
        automatic.current = resolved;
        current.set("e", resolved);
        history.replaceState(history.state, "", "#compare?" + current);
      }
    }
  }, [resolved, evaluation, query.isFetching, reference, candidate, tab]);
  function navigate(key: string, value: string) {
    const q = new URLSearchParams(params);
    if (resolved) q.set("e", resolved);
    if (value) q.set(key, value);
    else q.delete(key);
    location.hash = "compare?" + q;
  }
  function go(name: string) {
    navigate("view", name.toLowerCase());
  }
  useEffect(() => {
    head.current
      ?.querySelector('[aria-selected="true"]')
      ?.scrollIntoView?.({ inline: "nearest", block: "nearest" });
    if (head.current && head.current.getBoundingClientRect().top <= 1)
      head.current.scrollIntoView?.();
  }, [tab, !!data]);
  if (!data)
    return (
      <p role="status">
        {query.error
          ? "Comparison unavailable. Check saved evidence and checkpoint identities."
          : "Verifying saved evidence…"}
      </p>
    );
  const r = data.report;
  const props = {
    data,
    labels,
    options,
    set: (key: string, value: string) =>
      update((o) => ({ ...o, [key]: value })),
  };
  return (
    <>
      <div className="cmp-checks">
        Base: {data.lineage} ·{" "}
        {Object.entries(data.checks)
          .map(
            ([k, v]) =>
              k + ": " + (v == null ? "unknown" : v ? "matched" : "different"),
          )
          .join(" · ")}
      </div>
      {(data.matches.length > 0 || evaluation) && (
        <label>
          Evaluation evidence
          <select
            value={evaluation || r?.evaluation_id || ""}
            onChange={(e) => navigate("e", e.target.value)}
          >
            <option value="">Auto-select a unique match</option>
            {evaluation && !data.matches.some((m) => m.id === evaluation) && (
              <option value={evaluation}>Selected evidence unavailable</option>
            )}
            {data.matches.map((m) => (
              <option key={m.id} value={m.id}>
                {m.profile} · {m.date.slice(0, 10)} · {m.scorer} ·{" "}
                {m.replay ? "scoring replay" : "completed"} · {m.id.slice(0, 8)}{" "}
                {m.reverse ? "· reversed" : ""}
              </option>
            ))}
          </select>
        </label>
      )}
      {data.damaged.length > 0 && (
        <p role="alert">
          Could not verify saved evidence: {data.damaged.join(", ")}
        </p>
      )}
      {r ? (
        <button onClick={() => open(r.evaluation_id)}>
          Open source evaluation ↗
        </button>
      ) : data.matches.length > 1 ? (
        <p>Select one saved evaluation.</p>
      ) : (
        <p>
          No compatible direct evaluation.{" "}
          <button
            onClick={() =>
              open(
                "evaluation?" +
                  new URLSearchParams({ r: reference, c: candidate }),
              )
            }
          >
            Set up evaluation
          </button>
        </p>
      )}
      <div className="cmp-head" ref={head}>
        <div className="cmp-summary">
          <strong className="ref" title={labels[0]}>
            ● R · {labels[0]}
          </strong>
          <strong className="cand" title={labels[1]}>
            ◆ C · {labels[1]}
          </strong>
          <button
            onClick={() => {
              document.getElementById("pair")?.scrollIntoView();
              document
                .querySelector<HTMLSelectElement>("#pair select")
                ?.focus();
            }}
          >
            Edit
          </button>
        </div>
        <ComparisonTabs active={tab} go={go} />
      </div>
      {views.map((v) => (
        <div
          role="tabpanel"
          key={v}
          tabIndex={0}
          id={"panel-" + v}
          aria-labelledby={"view-" + v}
          hidden={v !== tab}
        >
          {v === tab &&
            (v === "Overview" ? (
              <Overview {...props} go={go} />
            ) : v === "Training" ? (
              <Training {...props} />
            ) : v === "Resources" ? (
              <Resources {...props} />
            ) : v === "Configuration" ? (
              <Configuration {...props} />
            ) : !r ? (
              <section>
                Verified paired evaluation unavailable. Training and
                configuration remain accessible.
              </section>
            ) : v === "Statistics" ? (
              <Statistics
                {...props}
                r={r}
                busy={edit.isPending}
                error={!!edit.error}
                submit={(statistics, save) => edit.mutate({ statistics, save })}
              />
            ) : (
              <Tasks
                {...props}
                r={r}
                diagnostics={v === "Diagnostics"}
                token={token}
              />
            ))}
        </div>
      ))}
    </>
  );
}
