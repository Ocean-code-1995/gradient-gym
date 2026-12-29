import { Orbit, Plus } from "lucide-react";
import type { jobs } from "../api/client";
import type { z } from "zod";
export function Navigation({
  id,
  exploring,
  rows,
  open,
}: {
  id: string;
  exploring: boolean;
  rows: z.infer<typeof jobs>;
  open: (key: string) => void;
}) {
  return (
    <aside>
      <h2>
        <Orbit /> Gradient Gym
      </h2>
      <button className="primary" onClick={() => open("")}>
        <Plus size={16} /> New experiment
      </button>
      <button onClick={() => open("experiments")}>Experiments</button>
      <button
        className={exploring ? "selected" : ""}
        onClick={() => open("explorer")}
      >
        Experiment Explorer
      </button>
      <button onClick={() => open("models")}>Models</button>
      <button onClick={() => open("analysis")}>Model Analysis</button>
      <button onClick={() => open("selections")}>Selections</button>
      <button onClick={() => open("checkpoints")}>Checkpoints</button>
      <small>RUN HISTORY</small>
      {rows.map((r) => (
        <button
          className={"entry " + (r.id === id ? "selected" : "")}
          key={r.id}
          onClick={() => open(r.id)}
        >
          {r.label} · {r.name}
          <span>
            {r.profile} · {r.stage} · {r.id.slice(0, 6)}
          </span>
        </button>
      ))}
    </aside>
  );
}
