import { Plot, type Trace } from "./Plot";
import { Switch } from "./ComparisonTabs";
import { display, type ViewProps, type Data } from "./comparison";
import { flatten } from "./contrast";

export function samples(
  arm: Data["arms"][number],
  training: boolean,
  normalized: boolean,
) {
  const start = training ? arm.window?.optimization_started : arm.start;
  const end = training
    ? arm.window?.optimization_completed
    : start != null && arm.duration
      ? start + arm.duration
      : undefined;
  if (start == null || (end != null && end <= start)) return [];
  if (end == null && (normalized || training)) return [];
  const scale = normalized && end != null ? 100 / (end - start) : 1;
  const rows = arm.resources?.samples ?? [];
  const replica = rows[0]?.replica,
    device = rows.find((s) => s.replica === replica && s.gpus.length)?.gpus[0]
      ?.device;
  return rows
    .filter(
      (s) =>
        s.replica === replica && s.at >= start && (end == null || s.at <= end),
    )
    .map((s) => {
      const gpu = s.gpus.find((g) => g.device === device);
      return {
        at: s.at,
        x: (s.at - start) * scale,
        values: [
          s.cpu,
          s.ram.used / 2 ** 30,
          gpu?.utilization ?? null,
          gpu ? gpu.used / 2 ** 30 : null,
        ],
      };
    });
}
export function Resources({ data, options: o, set, labels }: ViewProps) {
  const normalized = o.axis === "Progress",
    training = o.phase === "Training only";
  const arms = data.arms.map((a) => samples(a, training, normalized));
  return (
    <section>
      <header>
        <h2>Hardware resources</h2>
        <Switch
          label="Alignment"
          items={["Elapsed", "Progress"]}
          value={o.axis ?? "Elapsed"}
          change={(v) => set("axis", v)}
        />
        <Switch
          label="Time window"
          items={["Whole job", "Training only"]}
          value={o.phase ?? "Whole job"}
          change={(v) => set("phase", v)}
        />
        <Switch
          label="Summary"
          items={["Peak", "Average"]}
          value={o.summary ?? "Peak"}
          change={(v) => set("summary", v)}
        />
      </header>
      <p>
        First recorded host and GPU · samples within known boundaries · averages
        are unweighted sample means. Gaps over 7.5 s break lines. Sampled VRAM
        differs from allocator peak.
      </p>
      {arms.map((rows, i) => (
        <p key={i} className={i ? "cand" : "ref"}>
          {i ? "C" : "R"} ·{" "}
          {String(data.arms[i]?.config.gpu ?? "Hardware unknown")} ·{" "}
          {rows.length
            ? rows.length +
              " samples · " +
              new Date((rows[0]?.at ?? 0) * 1000).toISOString() +
              " onwards"
            : "Missing samples or timing"}
          {data.arms[i]?.resources?.truncated ? " · truncated" : ""} · job
          estimate USD {display(data.arms[i]?.metrics.estimate)}
        </p>
      ))}
      <div className="cmp-cols">
        {["CPU %", "System RAM GiB", "GPU %", "GPU VRAM GiB"].map((name, k) => {
          const plots: Trace[] = arms.map((rows, i) => ({
            name: (i ? "C " : "R ") + labels[i],
            role: i,
            points: rows.flatMap((s, j) => {
              const last = rows[j - 1],
                points: Trace["points"] = [[s.x, s.values[k] ?? null]];
              if (last && s.at - last.at > 7.5)
                points.unshift([(last.x + s.x) / 2, null]);
              return points;
            }),
          }));
          return (
            <div key={name}>
              <h3>{name}</h3>
              {plots.map((t, i) => {
                const vals = t.points.flatMap((p) =>
                  p[1] == null ? [] : [p[1]],
                );
                return (
                  <strong className={i ? "cand" : "ref"} key={i}>
                    {i ? " C" : "R"}{" "}
                    {display(
                      !vals.length
                        ? null
                        : o.summary === "Average"
                          ? vals.reduce((a, b) => a + b, 0) / vals.length
                          : Math.max(...vals),
                    )}{" "}
                  </strong>
                );
              })}
              <Plot
                traces={plots}
                x={normalized ? "Progress %" : "Elapsed s"}
                y={name}
                group="resources"
              />
            </div>
          );
        })}
      </div>
    </section>
  );
}
export function Configuration({ data, options: o, set }: ViewProps) {
  const [a = {}, b = {}] = data.arms.map((x) => flatten(x.config));
  const keys = Array.from(
    new Set([...Object.keys(a), ...Object.keys(b)]),
  ).sort();
  const selected = keys.filter(
    (k) => o.all || a[k] !== b[k] || a[k] === "null",
  );
  const match = data.matches.find((m) => m.id === data.report?.evaluation_id);
  return (
    <section>
      <header>
        <h2>Configuration</h2>
        <label>
          <input
            type="checkbox"
            checked={!o.all}
            onChange={(e) => set("all", e.target.checked ? "" : "all")}
          />{" "}
          Differences only
        </label>
      </header>
      <p>Unknown values do not establish equality. — means not recorded.</p>
      {[...new Set(selected.map((k) => k.split(".")[0]))].map((group) => (
        <details key={group} open={group === "training" || group === "model"}>
          <summary>{group}</summary>
          <table className="cmp-config">
            <thead>
              <tr>
                <th>Setting</th>
                <th>Reference</th>
                <th>Candidate</th>
              </tr>
            </thead>
            <tbody>
              {selected
                .filter((k) => k.split(".")[0] === group)
                .map((k) => (
                  <tr key={k}>
                    <th>{k}</th>
                    {[a, b].map((v, i) => (
                      <td key={i}>{v[k] === "null" ? "—" : (v[k] ?? "—")}</td>
                    ))}
                  </tr>
                ))}
            </tbody>
          </table>
        </details>
      ))}
      {match && (
        <details>
          <summary>Evaluation provenance</summary>
          <p>
            {match.profile} · {match.scorer} ·{" "}
            {match.reverse ? "reversed" : "original order"}
          </p>
          <pre>{JSON.stringify(match.settings, null, 2)}</pre>
          <p>Protocol SHA-256 · {match.protocol}</p>
          <p>Source manifest SHA-256 · {match.fingerprint}</p>
        </details>
      )}
    </section>
  );
}
