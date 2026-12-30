import { X } from "lucide-react";
import { InfoHint } from "../../../ui/InfoHint";
import { choices, useNewRun, type Props } from "./useNewRun";
import "./newRun.css";
/** Keep all three starting points in the same keyboard-accessible modal. */
export function NewRunDialog(props: Props) {
  const { close, apply, saving, history } = props;
  const {
    dialog,
    replacement,
    busy,
    name,
    reset,
    type,
    rows,
    kind,
    switchTo,
    query,
    options,
    filter,
    search,
    select,
    id,
    visible,
    move,
    confirmed,
    confirmGroup,
    original,
    error,
    blocked,
    proceed,
  } = useNewRun(props);
  return (
    <dialog
      className="new-run"
      ref={dialog}
      aria-labelledby="new-title"
      onCancel={close}
    >
      <header>
        <h2 id="new-title">
          {replacement ? "Unsaved training changes" : "New training run"}
        </h2>
        <button aria-label="Close new run" onClick={close}>
          <X size={18} />
        </button>
      </header>
      {replacement ? (
        <>
          <p>
            Replace the current training draft? Unsaved edits, including YAML,
            will be lost.
          </p>
          <footer>
            <button className="keep" onClick={close}>
              Keep editing
            </button>
            <button
              className="discard"
              disabled={saving}
              onClick={() => apply(replacement)}
            >
              Discard edits and continue
            </button>
          </footer>
        </>
      ) : (
        <>
          <fieldset disabled={busy}>
            <div>
              <label htmlFor="new-group">Experiment</label>{" "}
              <InfoHint topic="experiment" />
            </div>
            <input
              id="new-group"
              list="new-groups"
              placeholder="Select existing or type a new name"
              value={name}
              onChange={(e) => {
                reset();
                type(e.target.value);
              }}
            />
            <datalist id="new-groups">
              {[...new Set(rows.map((r) => r.name))].map((n) => (
                <option key={n} value={n} />
              ))}
            </datalist>
            {history.error && kind !== "copy" && (
              <p>Suggestions unavailable. Type an experiment name.</p>
            )}
            <fieldset>
              <legend>Starting point</legend>
              {choices.map(([value, title, hint]) => (
                <label className="source" key={value}>
                  <input
                    type="radio"
                    name="start"
                    checked={kind === value}
                    onChange={() => switchTo(value)}
                  />
                  <span>
                    {title}
                    <span>{hint}</span>
                  </span>
                </label>
              ))}
            </fieldset>
            {kind !== "scratch" &&
              (query.error ? (
                <p role="alert">
                  Could not load sources.{" "}
                  <button onClick={() => void query.refetch()}>Retry</button>
                </p>
              ) : query.isPending ? (
                <p role="status">Loading…</p>
              ) : !options.length ? (
                <p>
                  No {kind === "draft" ? "saved drafts" : "training runs"} here.{" "}
                  <button onClick={() => switchTo("scratch")}>
                    Start from scratch
                  </button>
                </p>
              ) : (
                <>
                  <input
                    type="search"
                    aria-label="Filter sources"
                    placeholder="Filter by name or ID"
                    value={filter}
                    onChange={(e) => {
                      reset();
                      search(e.target.value);
                      select("");
                    }}
                  />
                  <select
                    aria-label={
                      kind === "draft" ? "Saved draft" : "Training run"
                    }
                    value={id}
                    onChange={(e) => {
                      reset();
                      select(e.target.value);
                    }}
                  >
                    <option value="">
                      {visible.length ? "Select a source" : "No matches"}
                    </option>
                    {visible.map((o) => (
                      <option key={o.id} value={o.id}>
                        {o.label}
                      </option>
                    ))}
                  </select>
                  {move && (
                    <label>
                      <input
                        type="checkbox"
                        checked={confirmed}
                        onChange={(e) => confirmGroup(e.target.checked)}
                      />{" "}
                      Move draft from {original} to {name} on next save
                    </label>
                  )}
                </>
              ))}
          </fieldset>
          {error && <p role="alert">{error}</p>}
          <p role="status">
            {saving
              ? "Waiting for draft save…"
              : busy
                ? "Checking settings…"
                : !name.trim()
                  ? "Enter an experiment name to continue."
                  : "No job will start."}
          </p>
          <footer>
            <button onClick={close}>Cancel</button>
            <button
              className="primary"
              disabled={!!blocked}
              onClick={() => void proceed()}
            >
              Continue →
            </button>
          </footer>
        </>
      )}
    </dialog>
  );
}
