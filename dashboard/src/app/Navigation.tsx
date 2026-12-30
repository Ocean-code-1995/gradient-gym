import { Orbit, Plus } from "lucide-react";
import type { jobs } from "../api/client";
import type { z } from "zod";
import { useRef } from "react";
export const destinations: Record<string, string> = {
  overview: "Overview",
  models: "Models",
  datasets: "Datasets",
  analysis: "Model Analysis",
  selections: "Selections",
  checkpoints: "Checkpoints",
  experiments: "Experiments",
  live: "Live runs",
  compare: "Compare",
  explorer: "Experiment Explorer",
};
export function Navigation({
  page,
  rows,
  open,
}: {
  page: string;
  rows: z.infer<typeof jobs>;
  open: (key: string) => void;
}) {
  const drawer = useRef<HTMLDialogElement>(null);
  function go(key: string) {
    if (drawer.current?.open) drawer.current.close();
    open(key);
  }
  const content = (
    <nav aria-label="Workspace navigation">
      <h2>
        <Orbit /> Gradient Gym
      </h2>
      <button className="primary" onClick={() => go("")}>
        <Plus size={16} /> Run builder
      </button>
      {Object.entries(destinations).map(([key, title]) => (
        <div key={key}>
          {key === "models" && <small>LIBRARY</small>}
          {key === "experiments" && <small>EXPERIMENTS</small>}
          <button
            aria-current={page === key ? "page" : undefined}
            className={page === key ? "selected" : ""}
            onClick={() => go(key)}
          >
            {title}
          </button>
        </div>
      ))}
      <small>RECENT</small>
      {rows.slice(0, 8).map((r) => (
        <button
          className={"entry " + (r.id === page ? "selected" : "")}
          key={r.id}
          onClick={() => go(r.id)}
        >
          {r.label} · {r.name}
          <span>
            {r.profile} · {r.stage} · {r.id.slice(0, 6)}
          </span>
        </button>
      ))}
    </nav>
  );
  return (
    <>
      <aside>{content}</aside>
      <button
        className="menuButton"
        onClick={() => drawer.current?.showModal()}
      >
        Menu
      </button>
      <dialog aria-label="Navigation" ref={drawer}>
        <button onClick={() => drawer.current?.close()}>Close</button>
        {content}
      </dialog>
    </>
  );
}
