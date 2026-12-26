import { Info } from "lucide-react";
import { useState, useId } from "react";
const hints = {
  jobs: "Refreshing or reviewing is read-only. Each paid confirmation starts one job. Closing this tab does not cancel it. Reopen the run to catch up.",
  storage:
    "Metadata and metrics are always kept. Discarding the checkpoint or prepared data prevents later evaluation. Explicit prepare jobs retain their data.",
  explorer:
    "Choose completed evaluations with the same experiment and protocol. Each interval compares a candidate with its own base, not with another run.",
  loss: "Training loss is measured on assistant targets. Diamonds show validation only at measured steps.",
  profile:
    "Smoke uses synthetic examples. Quick runs ten real steps. Development uses all training groups and the configured validation split (39 tasks by default).",
  compare:
    "Mean fraction of tests passed per task. Resample paired task differences 5,000 times. The interval is conditional on these weights.",
  weights: "All model weights are updated. No LoRA or silent CPU fallback.",
  sample:
    "A label of −100 means this token provides context but does not contribute to the loss.",
};
export function InfoHint({ topic }: { topic: keyof typeof hints }) {
  const [open, set] = useState(false);
  const id = useId();
  return (
    <span className="hint">
      <button
        aria-label={"Help for " + topic}
        aria-describedby={id}
        aria-expanded={open}
        onClick={() => set(!open)}
        onBlur={() => set(false)}
        onKeyDown={(e) => {
          if (e.key === "Escape") {
            set(false);
            e.currentTarget.blur();
            e.currentTarget.focus();
            e.currentTarget.dataset.closed = "yes";
          }
        }}
        onFocus={(e) => delete e.currentTarget.dataset.closed}
      >
        <Info size={15} />
      </button>
      <span role="tooltip" id={id} className={open ? "show" : ""}>
        {hints[topic]}
      </span>
    </span>
  );
}
