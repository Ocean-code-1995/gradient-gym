import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, rootID, type Recipe } from "../../../../api/client";
import { InfoHint } from "../../../../ui/InfoHint";
import { budget, type Adapter } from "./contract";
import { MatrixDiagram } from "./MatrixDiagram";
import { linkedRank, RankControls } from "./RankControls";
import "./explorer.css";

export function MatrixExplorer({
  config,
  value,
  change,
  token,
}: {
  config: Recipe;
  value: Adapter;
  change: (edit: (c: Recipe) => void) => void;
  token: string;
}) {
  const [locked, link] = useState(true);
  const [rank, preview] = useState<number | null>(null);
  const [error, warn] = useState("");
  const [name, inspect] = useState("");
  const scan = { model: config.model.name, revision: config.model.revision };
  const query = useQuery({
    queryKey: ["adapter", rootID, scan, value],
    queryFn: () => api("lora/preview", budget, { scan, policy: value }, token),
    retry: false,
  });
  const data = query.data;
  const modules = data?.modules ?? [];
  const row =
    modules.find((m) => m.name === name) ??
    modules.find((m) => m.family === "q_proj") ??
    modules[0];
  function edit(next: Adapter) {
    warn("");
    change((c) => {
      c.training.selection = { ...next, fingerprint: null };
    });
  }
  if (!data || !row)
    return (
      <p role="status">
        {query.error?.message ?? "Reading pinned projection shapes…"}
      </p>
    );
  const [m, n] = row.shape;
  const r = rank ?? value.rank;
  const max = Math.min(...Object.values(data.shapes).flat());
  return (
    <div>
      <h3>
        LoRA matrix explorer <InfoHint topic="lora" />
      </h3>
      <label>
        Inspect projection
        <select value={row.name} onChange={(e) => inspect(e.target.value)}>
          {modules.map((p) => (
            <option key={p.name} value={p.name}>
              Block {p.block} · {p.family}
            </option>
          ))}
        </select>
      </label>
      <p>
        {data.shapes[row.name.replace(/\.weight$/, "")]
          ? "Targeted"
          : "Preview only · not targeted"}{" "}
        · m = output rows · n = input columns
      </p>
      <div
        className="lora-scroll"
        onKeyDown={(e) => {
          if (e.key === "Escape") preview(null);
        }}
      >
        <MatrixDiagram
          row={row}
          rank={r}
          max={max}
          preview={preview}
          commit={(v) => {
            preview(null);
            const next = linkedRank(value, v, locked);
            if (next) edit(next);
            else
              warn(
                "Unlock scaling or choose a rank yielding whole-number alpha.",
              );
          }}
        />
      </div>
      <p>
        Frozen W₀ · {(m * n).toLocaleString()} parameters · A {r} × {n} · B {m}{" "}
        × {r} · {((m + n) * r).toLocaleString()} adapter parameters (
        {((100 * (m + n) * r) / (m * n)).toFixed(2)}% of W₀)
      </p>
      <RankControls
        value={value}
        edit={edit}
        max={max}
        locked={locked}
        link={link}
        error={warn}
      />
      {error && <p role="alert">{error}</p>}
    </div>
  );
}
