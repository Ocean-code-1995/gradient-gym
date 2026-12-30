import type { Recipe } from "../../../api/client";
import { InfoHint } from "../../../ui/InfoHint";
import { suggestedRunName } from "./runNaming";

/** Edit the shared draft. Manual text remains literal even when it equals the suggestion. */
export function ExperimentIdentityHeader({
  config,
  change,
  groups,
  loading,
  error,
  issue,
}: {
  config: Recipe;
  change: (edit: (r: Recipe) => void) => void;
  groups: string[];
  loading: boolean;
  error: boolean;
  issue: string;
}) {
  const { name, run_name } = config.experiment;
  const automatic = run_name === null;
  const suggestion = suggestedRunName(config);
  return (
    <section className="identity-header">
      <div>
        <header>
          <label htmlFor="experiment-name">Experiment</label>
          <InfoHint topic="experiment" />
        </header>
        <input
          id="experiment-name"
          list="groups"
          autoComplete="off"
          placeholder="Select or create experiment"
          required
          value={name}
          aria-describedby="identity-status"
          onChange={(e) => change((r) => (r.experiment.name = e.target.value))}
        />
        <datalist id="groups">
          {[...new Set(groups)].map((group) => (
            <option key={group} value={group} />
          ))}
        </datalist>
        <small id="identity-status">
          {issue ||
            (!name.trim()
              ? "Choose or type an experiment before saving or reviewing."
              : groups.includes(name)
                ? "Existing experiment"
                : "New experiment name")}
        </small>
        {(loading || error || !groups.length) && (
          <small>
            {loading
              ? "Loading groups…"
              : error
                ? "History unavailable. Type a name."
                : "No previous runs in this root."}
          </small>
        )}
      </div>
      <div>
        <header>
          <label htmlFor="run-name">Run name</label>
          <small>{automatic ? "Automatic" : "Manual"}</small>
          <InfoHint topic="runName" />
        </header>
        <input
          id="run-name"
          placeholder="Choose a valid strategy"
          value={run_name ?? suggestion ?? ""}
          onChange={(e) =>
            change((r) => (r.experiment.run_name = e.target.value))
          }
          onBlur={() => {
            if (!automatic && !run_name.trim())
              change((r) => (r.experiment.run_name = null));
          }}
        />
        {!automatic && (
          <div className="group">
            <small>Suggested: {suggestion ?? "Unavailable"}</small>
            <button
              disabled={!suggestion}
              onClick={() => change((r) => (r.experiment.run_name = null))}
            >
              Use suggested name
            </button>
          </div>
        )}
      </div>
    </section>
  );
}
