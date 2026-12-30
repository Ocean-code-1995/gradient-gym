import { useRef, type PointerEvent } from "react";
import {
  type Boundary,
  type Portions,
  labels,
  limits,
  move,
  nearest,
  parts,
  percent,
} from "./splitEdits";

/** Capture a drag on the track; only release or a keyboard command commits. */
export function SplitTrack({
  value,
  three,
  quick,
  preview,
  commit,
}: {
  value: Portions;
  three: boolean;
  quick: boolean;
  preview: (s?: Portions) => void;
  commit: (s: Portions) => void;
}) {
  const active = useRef<Boundary>("train");
  const drag = useRef<{
    pointer: number;
    boundary: Boundary;
    start: number;
    offset: number;
  } | null>(null);
  const boundaries: Boundary[] = three ? ["train", "test"] : ["train"];
  function position(e: PointerEvent<HTMLDivElement>) {
    const rect = e.currentTarget.getBoundingClientRect();
    return (100 * (e.clientX - rect.left)) / Math.max(rect.width, 1);
  }
  const point = (b: Boundary) =>
    b === "train" ? percent(value.train) : percent(1 - value.test);
  function cancel() {
    drag.current = null;
    preview();
  }
  function update(e: PointerEvent<HTMLDivElement>, done: boolean) {
    const state = drag.current;
    if (!state || state.pointer !== e.pointerId) return;
    const next = move(
      value,
      state.boundary,
      Math.round(position(e) - state.offset),
      quick,
    );
    if (done) {
      cancel();
      if (next && (e.clientX !== state.start || !state.offset)) commit(next);
    } else preview(next);
  }
  const description = parts
    .slice(0, three ? 3 : 2)
    .map((k) => labels[k] + " " + percent(value[k]) + "%")
    .join(", ");
  return (
    <div
      className="split-track"
      title={description}
      onPointerDown={(e) => {
        if (e.button !== 0 || drag.current) return;
        const p = position(e);
        const handle = (e.target as HTMLElement)
          .closest("[data-boundary]")
          ?.getAttribute("data-boundary");
        const boundary =
          handle === "train" || handle === "test"
            ? handle
            : three
              ? nearest(value, p, active.current)
              : "train";
        e.currentTarget
          .querySelector<HTMLElement>('[data-boundary="' + boundary + '"]')
          ?.focus({ preventScroll: true });
        e.currentTarget.setPointerCapture(e.pointerId);
        drag.current = {
          pointer: e.pointerId,
          boundary,
          start: e.clientX,
          offset: handle ? p - point(boundary) : 0,
        };
        if (!handle) update(e, false);
      }}
      onPointerMove={(e) => update(e, false)}
      onPointerUp={(e) => update(e, true)}
      onPointerCancel={cancel}
      onLostPointerCapture={cancel}
    >
      <div className="split-fill">
        {parts.map((k) => (
          <span
            key={k}
            className={k}
            style={{ width: percent(value[k]) + "%" }}
          />
        ))}
      </div>
      {boundaries.map((b) => {
        const { min, max } = limits(value, b, quick);
        const at = point(b);
        return (
          <div
            key={b}
            data-boundary={b}
            role="slider"
            tabIndex={0}
            className={
              "split-thumb " + (three && value.validation < 0.09 ? b : "")
            }
            style={{ left: at + "%" }}
            aria-valuenow={at}
            aria-valuemin={Math.min(min, at)}
            aria-valuemax={Math.max(max, at)}
            aria-label={
              b === "train"
                ? "Training and validation boundary"
                : "Validation and test boundary"
            }
            aria-valuetext={description}
            onFocus={() => {
              active.current = b;
            }}
            onKeyDown={(e) => {
              if (e.key === "Escape") {
                cancel();
                return;
              }
              const targets: Record<string, number> = {
                Home: min,
                End: max,
                ArrowLeft: at - 1,
                ArrowDown: at - 1,
                ArrowRight: at + 1,
                ArrowUp: at + 1,
              };
              const p = targets[e.key];
              if (p === undefined || drag.current) return;
              e.preventDefault();
              const next = move(value, b, p, quick);
              if (next) commit(next);
            }}
          >
            <span>{at}%</span>
          </div>
        );
      })}
    </div>
  );
}
