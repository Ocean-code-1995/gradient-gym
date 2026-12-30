import { useState, useEffect } from "react";
import { InfoHint } from "../../../ui/InfoHint";
import { SplitTrack } from "./SplitTrack";
import {
  type Part,
  type Portions,
  parts,
  edit,
  labels,
  percent,
  fraction,
} from "./splitEdits";
import "./split.css";

type Props = {
  value: Portions;
  internal: boolean;
  quick: boolean;
  onChange: (value: Portions) => void;
  pending: (busy: boolean) => void;
};
const pairs = [
  [100, 0],
  [95, 5],
  [90, 10],
  [80, 20],
] as const;
const triples = [
  [80, 10, 10],
  [70, 15, 15],
  [60, 20, 20],
] as const;

/** Keep incomplete text and pointer previews out of the normalized recipe. */
export function DatasetSplitEditor({
  value,
  internal,
  quick,
  onChange,
  pending,
}: Props) {
  const [input, type] = useState<{ part: Part; text: string }>();
  const [drag, preview] = useState<Portions>();
  const typed = input?.text.trim()
    ? edit(value, input.part, Number(input.text), quick)
    : undefined;
  const shown = drag ?? typed ?? value;
  const conflict = !internal && value.test > 0;
  const three = internal || conflict;
  const presets = three ? triples : pairs;
  const matches = ([a, b, c = 0]: readonly [number, number, number?]) =>
    percent(shown.train) === a &&
    percent(shown.validation) === b &&
    percent(shown.test) === c;
  const invalid = !!input && !typed;
  useEffect(() => {
    pending(!!input || !!drag);
    return () => pending(false);
  }, [input, drag, pending]);
  function commit(next: Portions) {
    type(undefined);
    preview(undefined);
    onChange(next);
  }
  return (
    <div className="split-editor">
      <h2>
        Dataset split <InfoHint topic="split" />
      </h2>
      {conflict && (
        <p role="alert">
          This source requires an external benchmark. Return to local JSONL or
          explicitly remove the internal holdout.{" "}
          <button
            onClick={() =>
              commit({
                ...value,
                train: fraction(100 - percent(value.validation)),
                test: 0,
              })
            }
          >
            Move test groups to training
          </button>
        </p>
      )}
      <fieldset disabled={conflict}>
        <SplitTrack
          quick={quick}
          three={three}
          value={shown}
          preview={preview}
          commit={commit}
        />
        <div className="split-values">
          {parts.map((k) => {
            const name = labels[k];
            if (k === "test" && !three)
              return (
                <div key={k}>
                  Test<p>External MBPP benchmark</p>
                </div>
              );
            const p = percent(shown[k]);
            function adjust(delta: number) {
              const next = edit(value, k, percent(value[k]) + delta, quick);
              if (next) commit(next);
            }
            const button = (delta: number) => (
              <button
                aria-label={(delta < 0 ? "Decrease " : "Increase ") + name}
                disabled={!edit(value, k, p + delta, quick)}
                onClick={() => adjust(delta)}
              >
                {delta < 0 ? "−" : "+"}
              </button>
            );
            return (
              <div key={k}>
                <label htmlFor={"split-" + k}>
                  <i className={k} />
                  {name} %
                </label>
                <div className="group">
                  {button(-1)}
                  <input
                    id={"split-" + k}
                    type="number"
                    inputMode="decimal"
                    step="any"
                    min={0}
                    max={100}
                    aria-invalid={invalid && input.part === k}
                    value={input?.part === k ? input.text : p}
                    onChange={(e) => type({ part: k, text: e.target.value })}
                    onBlur={() => {
                      if (input?.part === k && typed) commit(typed);
                    }}
                    onKeyDown={(e) => {
                      if (e.key === "Escape") type(undefined);
                      if (e.key === "Enter") e.currentTarget.blur();
                      if (e.key === "ArrowUp" || e.key === "ArrowDown") {
                        e.preventDefault();
                        const next = edit(
                          value,
                          k,
                          p + (e.key === "ArrowUp" ? 1 : -1),
                          quick,
                        );
                        if (next) commit(next);
                      }
                    }}
                  />
                  {button(1)}
                </div>
              </div>
            );
          })}
        </div>
        {invalid && (
          <p role="alert">
            Enter a valid percentage. Keep training positive
            {quick ? " and validation above zero" : ""}.{" "}
            <button onClick={() => type(undefined)}>Discard edit</button>
          </p>
        )}
        <div className="group">
          {!presets.some(matches) && <small>Custom</small>}
          {presets.map(([a, b, c = 0]) => {
            const selected = matches([a, b, c]);
            return (
              <button
                key={a}
                disabled={quick && !b}
                aria-pressed={selected}
                className={selected ? "selected" : ""}
                onClick={() =>
                  commit({
                    train: fraction(a),
                    validation: fraction(b),
                    test: fraction(c),
                  })
                }
              >
                {selected ? "✓ " : ""}
                {three ? [a, b, c].join(" / ") : [a, b].join(" / ")}
              </button>
            );
          })}
        </div>
      </fieldset>
      <small>
        {three
          ? "Training and Test edits take from Validation. Validation edits take from Training."
          : "Drag, tap or enter a percentage. The benchmark stays separate."}
      </small>
      {quick && (
        <p role={value.validation ? "note" : "alert"}>
          Quick requires validation. Choose Development in Training for 100 / 0.
        </p>
      )}
    </div>
  );
}
