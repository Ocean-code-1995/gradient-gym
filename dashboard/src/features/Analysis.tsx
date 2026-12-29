import { useQuery, useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { z } from "zod";
import { api, rootID } from "../api/client";
import { InfoHint } from "../ui/InfoHint";
import "./analysis-grid.css";

const matrix = z.object({
  name: z.string(),
  shape: z.array(z.number()),
  family: z.string().nullable(),
  block: z.number().nullable(),
  count: z.number(),
  rank: z.number().optional(),
  snr: z.number().optional(),
});
const scan = z.object({
  id: z.string(),
  identity: z.object({
    model: z.string(),
    revision: z.string(),
    device: z.string(),
  }),
  modules: z.array(matrix),
  seconds: z.number(),
});
import { useEditor } from "./useEditor";
type Matrix = z.infer<typeof matrix>;
const count = (rows: Matrix[]) => rows.reduce((n, r) => n + r.count, 0);

type Handoff = {
  promote: (s: import("./useEditor").Saved) => void;
  copy: { s: import("./useEditor").Saved; match: boolean } | undefined;
};
export function Analysis({
  promote,
  copy,
  token,
  model,
}: Handoff & {
  token: string;
  model: import("./Library").ModelRef | undefined;
}) {
  const [revision, setRevision] = useState(
    model?.revision ?? "70d244cc86ccca08cf5af4e1e306ecf908b1ad5e",
  );
  const [device, setDevice] = useState("cpu");
  const [id, setId] = useState(String(copy?.s.policy.analysis_id ?? ""));
  const list = useQuery({
    queryKey: ["scans", rootID],
    queryFn: () => api("scans", z.array(z.string())),
  });
  const open = useQuery({
    queryKey: ["scan", rootID, id],
    enabled: !!id,
    queryFn: () => api("scans/" + id, scan),
  });
  const run = useMutation({
    mutationFn: () =>
      api("scans", scan, { revision, device, model: model?.name }, token),
    onSuccess: (data) => {
      void list.refetch();
      setId(data.id);
    },
  });
  const error = run.error || open.error || list.error;
  return (
    <>
      <section>
        <h2>
          Spectrum <InfoHint topic="spectrum" />
        </h2>
        <p>
          Local cached {model?.name ?? "Qwen/Qwen3-1.7B"} · no download or
          training
        </p>
        <label>
          Revision{" "}
          <input
            size={40}
            value={revision}
            onChange={(e) => setRevision(e.target.value)}
          />
        </label>
        <label>
          {" "}
          Device{" "}
          <select value={device} onChange={(e) => setDevice(e.target.value)}>
            {["cpu", "mps", "cuda"].map((d) => (
              <option key={d}>{d}</option>
            ))}
          </select>
        </label>
        <button
          disabled={run.isPending || !/^[a-f0-9]{40}$/.test(revision)}
          onClick={() => {
            if (
              confirm(
                "Scan cached matrices on " +
                  device +
                  "? This can take several minutes.",
              )
            )
              run.mutate();
          }}
        >
          {run.isPending ? "Scanning weights…" : "Run analysis"}
        </button>
        <label>
          {" "}
          Saved analysis{" "}
          <select value={id} onChange={(e) => setId(e.target.value)}>
            <option value="">Choose scan</option>
            {list.data?.map((k) => (
              <option value={k} key={k}>
                {k.slice(0, 12)}
              </option>
            ))}
          </select>
        </label>
        {error && <p role="alert">{error.message}</p>}
      </section>
      {open.data && (
        <Workspace
          promote={promote}
          copy={copy?.s.policy.analysis_id === id ? copy : undefined}
          key={id}
          data={open.data}
          token={token}
        />
      )}
    </>
  );
}

function Workspace({
  promote,
  copy,
  data,
  token,
}: Handoff & {
  data: z.infer<typeof scan>;
  token: string;
}) {
  const [percent, setPercent] = useState(25);
  const [embed, setEmbed] = useState(true);
  const [mode, setMode] = useState("Rank");
  const [focus, inspect] = useState<Matrix>();
  const rows = data.modules.filter((r) => r.family);
  const families = [...new Set(rows.map((r) => r.family!))].sort(
    (a, b) =>
      "q_proj k_proj v_proj o_proj gate_proj up_proj down_proj".indexOf(a) -
      "q_proj k_proj v_proj o_proj gate_proj up_proj down_proj".indexOf(b),
  );
  const blocks = [...new Set(rows.map((r) => r.block!))].sort((a, b) => a - b);
  const family = focus?.family ?? families[0];
  const ranked = rows
    .filter((r) => r.family === family)
    .sort((a, b) => Number(a.rank) - Number(b.rank));
  const editor = useEditor(data.id, token, rows, percent, embed, promote, copy);
  const selected = (r: Matrix) => editor.names.includes(r.name);
  const current = editor.ready
    ? {
        names: editor.names,
        trainable: count(data.modules.filter(selected)),
        total: count(data.modules),
      }
    : null;
  return (
    <section>
      <h2>
        {data.identity.model} · {data.identity.revision.slice(0, 10)}
      </h2>
      <p>
        {data.identity.device} · {data.seconds.toFixed(1)}s
      </p>
      {editor.controls}
      {editor.preset === "spectrum" && (
        <label>
          Top {percent}% per family{" "}
          <input
            type="range"
            min={1}
            max={100}
            value={percent}
            onChange={(e) => editor.update(() => setPercent(+e.target.value))}
          />
        </label>
      )}
      {editor.preset !== "random" && (
        <label>
          <input
            type="checkbox"
            checked={embed}
            onChange={(e) => editor.update(() => setEmbed(e.target.checked))}
          />{" "}
          Include embeddings and head
        </label>
      )}
      {current && (
        <p aria-live="polite">
          {rows.filter(selected).length}/{rows.length} projections ·{" "}
          {current.trainable.toLocaleString()} trainable (
          {((100 * current.trainable) / current.total).toFixed(1)}%) ·{" "}
          {(current.total - current.trainable).toLocaleString()} frozen ·{" "}
          {((2 * current.trainable) / 2 ** 30).toFixed(2)} GiB BF16 weights only
        </p>
      )}
      <label>
        Colour by{" "}
        <select value={mode} onChange={(e) => setMode(e.target.value)}>
          {["Rank", "SNR", "Selection"].map((m) => (
            <option key={m}>{m}</option>
          ))}
        </select>
      </label>{" "}
      · ✓ selected · darker fill = lower intensity
      <div className="matrixgrid">
        <table>
          <thead>
            <tr>
              <th>Block</th>
              {families.map((f) => (
                <th key={f}>
                  <button
                    disabled={!editor.editing}
                    onClick={() =>
                      editor.toggle(rows.filter((r) => r.family === f))
                    }
                  >
                    {f.replace("_proj", "")}
                  </button>
                </th>
              ))}
              <th>Trainable</th>
            </tr>
          </thead>
          <tbody>
            {blocks.map((b) => {
              const group = rows.filter((r) => r.block === b);
              return (
                <tr key={b}>
                  <th>
                    <button
                      disabled={!editor.editing}
                      onClick={() => editor.toggle(group)}
                    >
                      {b}
                    </button>
                  </th>
                  {families.map((f) => {
                    const r = group.find((x) => x.family === f);
                    if (!r) return <td key={f}>—</td>;
                    const t =
                      mode === "Rank"
                        ? 1 - (Number(r.rank) - 1) / blocks.length
                        : mode === "Selection"
                          ? Number(selected(r))
                          : Number(r.snr) /
                            Math.max(...rows.map((x) => Number(x.snr)), 1e-12);
                    return (
                      <td key={f}>
                        <button
                          title={r.name + " · SNR " + r.snr}
                          aria-label={r.name}
                          aria-pressed={selected(r)}
                          onFocus={() => inspect(r)}
                          onClick={() => {
                            inspect(r);
                            editor.toggle([r]);
                          }}
                          style={{
                            background:
                              "color-mix(in srgb,var(--mint) " +
                              45 * t +
                              "%,var(--panel))",
                          }}
                        >
                          {editor.include.includes(r.name)
                            ? "+ "
                            : editor.exclude.includes(r.name)
                              ? "− "
                              : selected(r)
                                ? "✓ "
                                : ""}
                          {mode === "SNR" ? r.snr?.toPrecision(2) : r.rank}
                        </button>
                      </td>
                    );
                  })}
                  <td>
                    <meter
                      max={count(group)}
                      value={count(group.filter(selected))}
                    />{" "}
                    {Math.round(
                      (100 * count(group.filter(selected))) / count(group),
                    )}
                    %
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {focus && (
        <p>
          {focus.name} · {focus.shape.join(" × ")} ·{" "}
          {focus.count.toLocaleString()} · SNR {focus.snr?.toPrecision(4)} ·
          rank {focus.rank}/{ranked.length}
        </p>
      )}
      <h3>{family} · highest to lowest SNR</h3>
      <div style={{ display: "flex", alignItems: "end", height: 120 }}>
        {ranked.map((r) => (
          <button
            key={r.name}
            title={r.name + " " + r.snr}
            aria-label={r.name + " rank " + r.rank}
            onClick={() => inspect(r)}
            style={{
              flex: 1,
              padding: 0,
              height:
                Math.max(3, (100 * Number(r.snr)) / (ranked[0]?.snr || 1)) +
                "%",
              background: selected(r) ? "var(--mint)" : "var(--sub)",
            }}
          />
        ))}
      </div>
      <details>
        <summary>Parameter breakdown</summary>
        {[...families, null].map((f) => (
          <p key={String(f)}>
            {f ?? "Other weights"} ·{" "}
            {count(
              data.modules.filter((r) => r.family === f && selected(r)),
            ).toLocaleString()}{" "}
            trainable
          </p>
        ))}
      </details>
    </section>
  );
}
