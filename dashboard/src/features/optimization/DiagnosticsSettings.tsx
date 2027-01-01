import { useState } from "react";
import type { Recipe } from "../../api/client";
import { InfoHint } from "../../ui/InfoHint";
type Policy = NonNullable<Recipe["training"]["diagnostics"]>;
const titles = {
  histogram: "Gradient histograms",
  percentiles: "Gradient percentiles",
  update_rms: "Absolute parameter updates",
  relative_change: "Relative parameter updates",
  rms: "Gradient RMS",
  contribution: "Gradient contribution",
  maximum: "Maximum absolute gradient",
  zeros: "Zero gradient fraction",
  grad_norm: "Global gradient norm",
  clipping: "Gradient clipping",
  learning_rate: "Learning rate",
};
const modes = ["off", "standard", "detailed", "research", "custom"];
const standard = ["grad_norm", "clipping", "learning_rate"];
const updates = ["update_rms", "relative_change"];
const sampled = [...updates, "histogram", "percentiles"];
const presets: Record<string, string[]> = {
  off: [],
  standard,
  detailed: Object.keys(titles).filter((k) => !sampled.includes(k)),
  research: Object.keys(titles).filter((k) => !updates.includes(k)),
};
type Preview = {
  enabled: string[];
  steps: number | null;
  captures?: number | null | undefined;
};
/** Edit the draft only. The builder verifies the active choices for review. */
export function DiagnosticsSettings({
  value,
  change,
  preview,
  smoke,
}: {
  value: Policy | undefined;
  change?: (p: Policy) => void;
  preview?: Preview | undefined;
  smoke?: boolean;
}) {
  const p: Policy = value ?? { mode: "standard", measurements: [] },
    custom = p.mode === "custom";
  const enabled =
    p.mode === "research" && p.updates
      ? Object.keys(titles)
      : (presets[p.mode] ?? p.measurements);
  const [start, setStart] = useState("standard");
  function select(mode: string, keys: string[] = enabled) {
    const modules = (presets[mode] ?? keys).some((k) => !standard.includes(k));
    change?.({
      mode,
      measurements: mode === "custom" ? keys : [],
      ...((presets[mode] ?? keys).some((k) => sampled.includes(k))
        ? {
            sample_size: p.sample_size ?? 4096,
            sample_scope: p.sample_scope ?? [],
            sample_seed: p.sample_seed ?? 42,
          }
        : {}),
      ...(modules
        ? {
            interval: p.interval ?? 10,
            scope: mode === "custom" ? (p.scope ?? []) : [],
          }
        : {}),
    });
  }
  const rows = (
    <>
      {(Object.keys(titles) as Array<keyof typeof titles>).map(
        (k) =>
          ((custom && change) || enabled.includes(k)) && (
            <div
              key={k}
              style={{
                display: "flex",
                justifyContent: "space-between",
                maxWidth: 530,
              }}
            >
              <label>
                {custom && change ? (
                  <input
                    type="checkbox"
                    checked={enabled.includes(k)}
                    onChange={(e) =>
                      select(
                        "custom",
                        e.target.checked
                          ? [...enabled, k]
                          : enabled.filter((t) => t !== k),
                      )
                    }
                  />
                ) : (
                  "✓ "
                )}{" "}
                {titles[k]}
              </label>
              <InfoHint
                topic={k}
                detail="Only recorded observations can be shown after training."
              />
            </div>
          ),
      )}
    </>
  );
  return (
    <div>
      <h3>
        Gradient diagnostics <InfoHint topic="diagnostics" /> · {p.mode}
      </h3>
      {change && (
        <div className="group" role="radiogroup" aria-label="Diagnostic mode">
          {modes.map((m) => (
            <label key={m}>
              <input
                type="radio"
                name="diagnostic-mode"
                checked={p.mode === m}
                onChange={() => {
                  if (m === "custom") setStart(p.mode);
                  select(m);
                }}
              />{" "}
              {m[0]?.toUpperCase()}
              {m.slice(1)}
            </label>
          ))}
        </div>
      )}
      {p.mode === "research" && change && (
        <div>
          <label>
            <input
              type="checkbox"
              checked={p.updates ?? false}
              onChange={(e) => change({ ...p, updates: e.target.checked })}
            />{" "}
            Include sampled parameter updates
          </label>{" "}
          <InfoHint topic="updates" />
        </div>
      )}
      {smoke && <p>Synthetic replay · no diagnostic capture</p>}
      {custom && change && (
        <div>
          Start from preset{" "}
          <select
            aria-label="Diagnostic preset"
            value={start}
            onChange={(e) => {
              setStart(e.target.value);
              select("custom", presets[e.target.value]);
            }}
          >
            {Object.keys(presets).map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
          <button
            type="button"
            onClick={() => select("custom", presets[start])}
          >
            Reset
          </button>
        </div>
      )}
      {enabled.some((k) => !standard.includes(k)) && (
        <div>
          <label>
            Record every{" "}
            <input
              type="number"
              min={1}
              max={10000}
              disabled={!change}
              value={p.interval ?? 10}
              onChange={(e) =>
                change?.({ ...p, interval: Number(e.target.value) })
              }
            />{" "}
            updates · plus first and final
          </label>{" "}
          <InfoHint topic="captureInterval" />
          <p>
            Module scope <InfoHint topic="scope" /> ·{" "}
            {p.scope?.join(", ") || "All trainable tensors"}
          </p>
          {change && custom && (
            <select
              aria-label="Module scope"
              value={p.scope?.[0] ?? ""}
              onChange={(e) =>
                change({ ...p, scope: e.target.value ? [e.target.value] : [] })
              }
            >
              <option value="">All trainable tensors</option>
              {[
                "q_proj",
                "k_proj",
                "v_proj",
                "o_proj",
                "up_proj",
                "gate_proj",
                "down_proj",
              ].map((k) => (
                <option key={k}>{k}</option>
              ))}
            </select>
          )}
          {p.scope?.length && enabled.includes("contribution") ? (
            <p role="alert">
              Choose all trainable tensors or deselect contribution.
            </p>
          ) : null}
          {!smoke && (
            <p>
              {preview?.captures ?? "Unknown"} planned captures · Additional
              scans · up to 512 KiB per capture, 64 MiB or 512 frames per run
            </p>
          )}
        </div>
      )}
      {enabled.some((k) => sampled.includes(k)) && (
        <details>
          <summary>
            Advanced sampling · {p.sample_size ?? 4096} per tensor ·{" "}
            {p.sample_scope?.join(", ") || "All in scope"}
          </summary>
          <label>
            Sample limit
            <input
              type="number"
              min={1}
              max={4096}
              value={p.sample_size ?? 4096}
              disabled={!change}
              onChange={(e) =>
                change?.({ ...p, sample_size: Number(e.target.value) })
              }
            />
          </label>
          <label>
            Sampling seed
            <input
              type="number"
              min={0}
              value={p.sample_seed ?? 42}
              disabled={!change}
              onChange={(e) =>
                change?.({ ...p, sample_seed: Number(e.target.value) })
              }
            />
          </label>
          <label>
            Sample within module scope
            <select
              multiple
              disabled={!change}
              value={p.sample_scope ?? []}
              onChange={(e) =>
                change?.({
                  ...p,
                  sample_scope: Array.from(
                    e.target.selectedOptions,
                    (o) => o.value,
                  ),
                })
              }
            >
              {[
                "q_proj",
                "k_proj",
                "v_proj",
                "o_proj",
                "gate_proj",
                "up_proj",
                "down_proj",
              ].map((k) => (
                <option key={k}>{k}</option>
              ))}
            </select>
          </label>
          <InfoHint topic="sampling" />
        </details>
      )}
      {!enabled.length && !custom ? (
        <p>
          {custom
            ? "Select a measurement or choose Off."
            : "No optional diagnostics. Loss, progress and safeguards stay active."}
        </p>
      ) : (
        <>
          {!enabled.length && <p role="alert">Choose a measurement or Off.</p>}
          {change ? (
            rows
          ) : (
            <details>
              <summary>{enabled.length} measurements</summary>
              {rows}
            </details>
          )}
          {change && !smoke && (
            <p>
              {preview
                ? "Available trends · " +
                  preview.enabled
                    .map((k) => titles[k as keyof typeof titles])
                    .join(" · ")
                : "Awaiting validated selection"}
            </p>
          )}
        </>
      )}
    </div>
  );
}
