import { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  QueryClient,
  QueryClientProvider,
  useQuery,
} from "@tanstack/react-query";
import { Activity, Plus, Orbit, ArrowRight } from "lucide-react";
import { z } from "zod";
import YAML from "yaml";
import { api, recipe, session, jobs, useRun, type Recipe } from "./transport";
import { InfoHint } from "./ui/InfoHint";
import { Results } from "./features/Results";
import "@fontsource-variable/geist";
import "@fontsource-variable/geist-mono";
import "./style.css";

function App() {
  const [theme, setTheme] = useState(localStorage.getItem("theme") ?? "dark");
  const [id, select] = useState(location.hash.slice(1));
  const [profile, choose] = useState("smoke");
  const [invalid, setInvalid] = useState(false);
  const [draft, edit] = useState<Recipe>();
  const [error, warn] = useState("");
  const [message, notify] = useState("");
  const [busy, wait] = useState(false);
  const [review, setReview] = useState<{
    cfg: Recipe;
    action: string;
    mode: string;
    key: string;
    source?: string;
  }>();
  const auth = useQuery({
    queryKey: ["session"],
    queryFn: () => api("session", session),
    staleTime: Infinity,
  });
  const history = useQuery({
    queryKey: ["jobs"],
    queryFn: () => api("runs", jobs),
    refetchInterval: 2500,
  });
  const current = useRun(id);
  useEffect(() => {
    localStorage.setItem("theme", theme);
    document.documentElement.dataset.theme = theme;
  }, [theme]);
  useEffect(() => {
    const navigate = () => {
      select(location.hash.slice(1));
      setReview(undefined);
    };
    window.addEventListener("hashchange", navigate);
    return () => window.removeEventListener("hashchange", navigate);
  }, []);
  const config = draft ?? auth.data?.recipe;
  if (!config || !auth.data)
    return <main>{auth.error?.message ?? "Connecting to Gradient Gym…"}</main>;
  const token = auth.data.token;
  const open = (key: string) => {
    location.hash = key;
    select(key);
    setReview(undefined);
    warn("");
    notify("");
  };
  const change = (fn: (r: Recipe) => void) => {
    const next = structuredClone(config);
    fn(next);
    edit(next);
    setReview(undefined);
    notify("");
  };
  const check = async (
    action: string,
    cfg = config,
    mode = profile,
    source?: string,
  ) => {
    wait(true);
    warn("");
    notify("");
    setReview(undefined);
    try {
      const resolved = await api("check", recipe, cfg, token);
      if (action === "doctor")
        notify(
          JSON.stringify(
            await api("doctor", z.record(z.string(), z.string()), cfg, token),
          ),
        );
      else
        setReview({
          cfg: resolved,
          action,
          mode,
          key: crypto.randomUUID().replaceAll("-", ""),
          ...(source ? { source } : {}),
        });
    } catch (e) {
      warn(String(e));
    } finally {
      wait(false);
    }
  };
  const start = async () => {
    if (!review) return;
    wait(true);
    try {
      const { cfg, mode, ...other } = review;
      const result = await api(
        "runs",
        z.object({ id: z.string() }),
        { ...other, recipe: cfg, profile: mode },
        token,
      );
      open(result.id);
      void history.refetch();
    } catch (e) {
      warn(String(e));
    } finally {
      wait(false);
    }
  };
  const run = current.data;
  const yaml = YAML.stringify(config);
  const low = config.training.optimizer === "adafactor";
  return (
    <div className="layout">
      <aside>
        <h2>
          <Orbit /> Gradient Gym
        </h2>
        <button className="primary" onClick={() => open("")}>
          <Plus size={16} /> New experiment
        </button>
        <small>RUN HISTORY</small>
        {history.data?.map((r) => (
          <button
            className={"entry " + (r.id === id ? "selected" : "")}
            key={r.id}
            onClick={() => open(r.id)}
          >
            {r.name}
            <span>
              {r.profile} · {r.stage} · {r.id.slice(0, 6)}
            </span>
          </button>
        ))}
      </aside>
      <main>
        <header>
          <span>Workspace　/　{id ? "Run detail" : "New experiment"}</span>
          <select
            aria-label="Appearance"
            value={theme}
            onChange={(e) => setTheme(e.target.value)}
          >
            {["dark", "light", "system"].map((v) => (
              <option key={v}>{v}</option>
            ))}
          </select>
        </header>
        <h1>
          {run?.name ?? "MBPP experiment"} <Activity />
        </h1>
        {current.stale && <p>Connection interrupted · restoring history</p>}
        {(error || current.error || history.error) && (
          <p role="alert">
            {error || current.error?.message || history.error?.message}
          </p>
        )}
        {review ? (
          <section>
            <h2>
              Review · {review.mode} / {review.action}
            </h2>
            <p>
              {review.mode === "smoke"
                ? "Offline simulation. No GPU or model."
                : "Local execution only. May download public weights and datasets. Real runs require a GPU and Docker."}
            </p>
            {review.source && (
              <p>
                Source: {review.source} ·{" "}
                {review.action === "resume"
                  ? "Starts training from the original base; reuses compatible baseline scores."
                  : "Evaluation only, no training."}
              </p>
            )}
            <pre>{YAML.stringify(review.cfg)}</pre>
            <button onClick={() => setReview(undefined)}>Back</button>
            <button
              className="primary"
              disabled={busy}
              onClick={() => void start()}
            >
              Confirm {review.action}
            </button>
          </section>
        ) : run ? (
          <Results
            key={id}
            run={run}
            theme={theme}
            active={current.active}
            token={token}
            resume={() => void check("resume", run.recipe, run.profile, id)}
            retest={(fresh) =>
              void check(
                fresh ? "fresh" : "evaluate",
                run.recipe,
                run.profile,
                id,
              )
            }
          />
        ) : id ? (
          <p>Reading run…</p>
        ) : (
          <>
            <section>
              <header>
                <h2>
                  Experiment setup <InfoHint topic="profile" />
                </h2>
                <b>01 / Configure</b>
              </header>
              <div className="group">
                {["smoke", "quick", "development"].map((v) => (
                  <button
                    className={profile === v ? "selected" : ""}
                    key={v}
                    onClick={() => choose(v)}
                  >
                    {v}
                  </button>
                ))}
              </div>
              <p>
                {profile === "smoke"
                  ? "Synthetic replay · 10 simulated updates · no compute"
                  : profile === "quick"
                    ? "16 training tasks · 8 evaluation tasks · 10 optimizer steps"
                    : "All grouped tasks · 3 attempts per validation problem"}
              </p>
              <div className="grid">
                <label>
                  Optimizer
                  <select
                    value={low ? "adafactor" : "adamw_torch"}
                    onChange={(e) =>
                      change((c) => {
                        c.training.optimizer = e.target.value;
                      })
                    }
                  >
                    <option value="adamw_torch">AdamW · reference</option>
                    <option value="adafactor">Adafactor · lower memory</option>
                  </select>
                </label>
                <label>
                  Accumulation steps
                  <input
                    type="number"
                    min="1"
                    value={config.training.batch.gradient_accumulation_steps}
                    onChange={(e) =>
                      change(
                        (c) =>
                          (c.training.batch.gradient_accumulation_steps =
                            Number(e.target.value)),
                      )
                    }
                  />
                </label>
                <label>
                  Base model
                  <select
                    value={config.model.name}
                    onChange={(e) =>
                      change((c) => {
                        c.model.name = e.target.value;
                        c.model.revision = "main";
                      })
                    }
                  >
                    {["Qwen/Qwen3-1.7B", "Qwen/Qwen3-0.6B"].map((v) => (
                      <option key={v}>{v}</option>
                    ))}
                  </select>
                </label>
                <label>
                  Dataset · MBPP course or JSONL under data/
                  <input
                    value={config.data.dataset}
                    onChange={(e) =>
                      change((c) => (c.data.dataset = e.target.value))
                    }
                  />
                </label>
                <label>
                  Learning rate
                  <input
                    type="number"
                    step="any"
                    value={config.training.learning_rate}
                    onChange={(e) =>
                      change(
                        (c) =>
                          (c.training.learning_rate = Number(e.target.value)),
                      )
                    }
                  />
                </label>
                <label>
                  Microbatch
                  <input
                    type="number"
                    min="1"
                    value={config.training.batch.per_device}
                    onChange={(e) =>
                      change(
                        (c) =>
                          (c.training.batch.per_device = Number(
                            e.target.value,
                          )),
                      )
                    }
                  />
                </label>
              </div>
              {profile !== "smoke" && (
                <button
                  onClick={() => {
                    change((c) => {
                      c.model.name = "Qwen/Qwen3-0.6B";
                      c.model.revision = "main";
                      c.training.optimizer = "adafactor";
                      c.training.batch = {
                        per_device: 1,
                        gradient_accumulation_steps: 1,
                      };
                      c.experiment.name = "mbpp-local-quick";
                    });
                    choose("quick");
                  }}
                >
                  Use local Quick · 0.6B · Adafactor, batch 1
                </button>
              )}
              <p>
                Full SFT <InfoHint topic="weights" />
                　·　TRL / NLL　·　Assistant only　·　
                {config.data.split.validation * 100}% validation
              </p>
              <details>
                <summary>Advanced settings & YAML</summary>
                <textarea
                  key={yaml}
                  defaultValue={yaml}
                  aria-label="Experiment YAML"
                  onBlur={(e) => {
                    try {
                      edit(recipe.parse(YAML.parse(e.target.value)));
                      setInvalid(false);
                      warn("");
                    } catch (err) {
                      setInvalid(true);
                      warn(String(err));
                    }
                  }}
                />
                <a
                  download="recipe.yaml"
                  href={
                    "data:text/yaml;charset=utf-8," + encodeURIComponent(yaml)
                  }
                >
                  Export YAML
                </a>
                <button
                  onClick={() =>
                    void navigator.clipboard.writeText(
                      "gradient-gym run recipe.yaml --profile " + profile,
                    )
                  }
                >
                  Copy CLI
                </button>
              </details>
            </section>
            <section>
              <header>
                <div>
                  {["doctor", "validate", "prepare", "baseline"].map((a) => (
                    <button
                      disabled={busy || invalid || profile === "smoke"}
                      key={a}
                      onClick={() => void check(a)}
                    >
                      {a}
                    </button>
                  ))}
                </div>
                <button
                  disabled={busy || invalid}
                  className="primary"
                  onClick={() => void check("run")}
                >
                  Review {profile} <ArrowRight size={15} />
                </button>
              </header>
              {message && <pre>{message}</pre>}
            </section>
          </>
        )}
      </main>
    </div>
  );
}
const root = document.getElementById("root");
if (root)
  createRoot(root).render(
    <QueryClientProvider client={new QueryClient()}>
      <App />
    </QueryClientProvider>,
  );
