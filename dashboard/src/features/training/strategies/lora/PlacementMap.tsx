import { useState } from "react";
import { balanced, type Adapter, type Projection } from "./contract";
const path = (m: Projection) => m.name.replace(/\.weight$/, "");
export function targetNames(rows: Projection[], policy: Adapter) {
  const { paths, blocks, families } = policy.targets;
  return new Set(
    paths ??
      rows
        .filter(
          (m) =>
            families?.includes(m.family) &&
            (!blocks || blocks === "all" || blocks.includes(m.block)),
        )
        .map(path),
  );
}

/** Toggle eligible rows, columns or projections without coupling focus to selection. */
export function PlacementMap({
  rows,
  value,
  edit,
  inspect,
  selected,
}: {
  rows: Projection[];
  value: Adapter;
  edit: (a: Adapter) => void;
  inspect: (s: string) => void;
  selected: string;
}) {
  const blocks = [...new Set(rows.map((m) => m.block))].sort((a, b) => a - b);
  const families = [
    "q_proj",
    "k_proj",
    "v_proj",
    "o_proj",
    "gate_proj",
    "up_proj",
    "down_proj",
  ].filter((f) => rows.some((m) => m.family === f));
  const active = targetNames(rows, value);
  const [from, start] = useState(0),
    [to, end] = useState(blocks.at(-1) ?? 0);
  const [error, warn] = useState("");
  function apply(paths: string[]) {
    if (!paths.length) return warn("Keep at least one projection selected.");
    warn("");
    edit({ ...value, targets: { paths: paths.sort() } });
  }
  function toggle(items: Projection[], label: string, caption: string) {
    const all = items.every((m) => active.has(path(m)));
    const mixed = !all && items.some((m) => active.has(path(m)));
    return (
      <button
        type="button"
        aria-label={label}
        aria-pressed={mixed ? "mixed" : all}
        onClick={() => {
          const updated = new Set(active);
          for (const m of items)
            if (all) updated.delete(path(m));
            else updated.add(path(m));
          apply([...updated]);
        }}
      >
        {caption || (all ? "■" : "□")}
        {mixed ? " −" : ""}
      </button>
    );
  }
  const qv = ["q_proj", "v_proj"],
    attention = families.filter((f) => /^[qkvo]_/.test(f));
  function replace(next: Adapter) {
    if (value.targets.paths && !confirm("Replace custom placement?")) return;
    warn("");
    edit(next);
  }
  const presets: [string, number, string[]][] = [
    ["Lightweight", 8, qv],
    ["Balanced", 16, attention],
    ["High capacity", 64, families],
  ];
  return (
    <>
      <h3>
        Adapter placement · {active.size} / {rows.length} projections
      </h3>
      <div className="lora-row">
        {presets.map(([name, r, group]) => (
          <button
            type="button"
            key={name}
            onClick={() =>
              replace({
                ...balanced,
                rank: r,
                alpha: 2 * r,
                targets: { families: group, blocks: "all" },
              })
            }
          >
            {name} · r{r}
          </button>
        ))}
      </div>
      <div className="lora-row">
        {presets.map(([name, , group], i) => (
          <button
            type="button"
            key={name}
            onClick={() =>
              replace({ ...value, targets: { families: group, blocks: "all" } })
            }
          >
            {["Query + Value", "All attention", "All linear"][i]}
          </button>
        ))}
        <span>{value.targets.paths ? "Custom" : "Family selection"}</span>
      </div>
      <div className="lora-row">
        <label>
          From block
          <input
            type="number"
            min={0}
            value={from}
            onChange={(e) => start(+e.target.value)}
          />
        </label>
        <label>
          Through block
          <input
            type="number"
            min={0}
            value={to}
            onChange={(e) => end(+e.target.value)}
          />
        </label>
        <button
          type="button"
          disabled={!blocks.includes(from) || !blocks.includes(to) || from > to}
          onClick={() => {
            const chosen = new Set(
              rows.filter((m) => active.has(path(m))).map((m) => m.family),
            );
            replace({
              ...value,
              targets: {
                paths: rows
                  .filter(
                    (m) =>
                      chosen.has(m.family) && m.block >= from && m.block <= to,
                  )
                  .map(path)
                  .sort(),
              },
            });
          }}
        >
          Apply range to selected families
        </button>
      </div>
      <p>
        Focus to inspect · Space or click to toggle · ■ enabled · □ frozen · −
        mixed
      </p>
      {error && <p role="alert">{error}</p>}
      <div className="placement lora-row">
        <table>
          <thead>
            <tr>
              <th>Block</th>
              {families.map((f) => (
                <th key={f}>
                  {toggle(
                    rows.filter((m) => m.family === f),
                    "Toggle " + f,
                    f.replace("_proj", ""),
                  )}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {blocks.map((b) => {
              const group = rows.filter((m) => m.block === b);
              return (
                <tr key={b}>
                  <th>{toggle(group, "Toggle block " + b, String(b))}</th>
                  {families.map((f) => {
                    const m = group.find((m) => m.family === f);
                    return (
                      <td
                        key={f}
                        onFocus={() => m && inspect(m.name)}
                        data-inspected={selected === m?.name}
                      >
                        {m ? toggle([m], "Block " + b + " " + f, "") : "—"}
                      </td>
                    );
                  })}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </>
  );
}
