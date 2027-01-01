import { Info } from "lucide-react";
import { useState, useId } from "react";
const hints = {
  diagnostics:
    "Choose what to record before launch. Off retains losses and safety checks.",
  histogram:
    "Inspect the spread of signed gradients. Counts are sampled, not raw weights.",
  percentiles:
    "Track typical values and tails. These are not confidence intervals.",
  sampling:
    "No selection samples all in scope. A smaller sample saves work but can miss rare extremes. Detailed scans are independent.",
  updates:
    "Measure how much weights actually change. Uses temporary before and after samples; raw weights are not saved.",
  update_rms:
    "Typical sampled movement in weight units. Magnitude alone does not indicate improvement.",
  relative_change:
    "Change divided by the starting weight norm. Undefined if the starting sample is zero.",
  rms: "Typical gradient magnitude per coordinate. Compare tensors of different sizes.",
  contribution:
    "Share of summed squared gradients, not share of learning. Requires all trainable tensors.",
  maximum: "Largest absolute gradient. One outlier may dominate.",
  zeros: "Fraction of exact zeros. Frozen weights are not zeros.",
  captureInterval: "Frequent scans cost more. Sparse scans may miss spikes.",
  scope:
    "Restrict measurement to trainable projections. Global shares need complete coverage.",
  grad_norm:
    "Spot unusually large learning signals. A larger trainable model may have a larger norm.",
  clipping: "Check threshold exceedances. Recording never changes clipping.",
  learning_rate:
    "Compare scheduled step size with loss changes. It is not the weight change.",
  lora: "The base stays frozen. Drag B horizontally or A vertically to change their shared rank. Dashed ΔW is an implicit update, not another trained matrix.",
  experiment:
    "Groups related runs in this output root. Choose a previous group or type a new name.",
  runName:
    "Labels one execution, not the output model. Clear a manual label to resume automatic naming.",
  split:
    "All traces of a task stay together. The split seed determines task assignment. Percentages refer to the source pool before profile limits.",
  spectrum:
    "Ranks are within each projection family. A high SNR is not evidence of task performance. The cutoff counts matrices, not parameters.",
  threshold:
    "The smallest improvement you consider worthwhile, in percentage points. The interval clears this target only if its lower end is above the line. Change it in Statistical settings. Hiding the line only changes the chart.",
  interval:
    "Resample whole paired tasks with replacement at the original task count. The interval estimates mean gain, not variation across training seeds.",
  direction:
    "The two-sided exact sign test asks whether wins and losses are equally likely among changed tasks. It ignores the size of the changes.",
  behavior:
    "Tool errors count generations with at least one error, not the number of failed calls. These summaries are descriptive.",
  stability:
    "Subset draws use distinct tasks without replacement. Their central 95% range describes sensitivity to task choice, not a confidence interval.",
  progress:
    "Each model generates three solutions per task. The running mean measures the fraction of tests passed, not the percentage of fully solved tasks. Gain uses the reported paired difference.",
  resources:
    "Hover or focus a metric to highlight its line. Click or press Space to show or hide it. Solid lines show utilization, dashed lines show memory. Sampled provider memory includes reservations. Gaps mean no readings, not zero use. Times on the chart are local; summaries exclude gaps.",
  timeline:
    "Expand milestones for original events. Step rows combine matching training and validation measurements. A dash means not measured.",
  jobs: "Refreshing or reviewing is read-only. Each paid confirmation starts one job. Closing this tab does not cancel it. Reopen the run to catch up.",
  storage:
    "Metadata and metrics are always kept. Discarding the checkpoint or prepared data prevents later evaluation. Explicit prepare jobs retain their data.",
  explorer:
    "Choose completed evaluations with the same experiment and protocol. Each interval compares a candidate with its chosen reference, not with another run.",
  loss: "Training loss is measured on assistant targets. Diamonds show validation only at measured steps.",
  profile:
    "Smoke uses synthetic examples. Quick uses a limited set of tasks and updates. Development uses all training groups and the configured validation split (39 tasks by default).",
  compare:
    "MBPP scores include the shown example. The interval resamples paired task differences and is conditional on these weights.",
  weights:
    "Full enables all parameters. A saved selection pins its source model and trains only the reviewed tensors.",
  sample:
    "A label of −100 means this token provides context but does not contribute to the loss.",
};
export function InfoHint({
  topic,
  detail,
}: {
  topic: keyof typeof hints;
  detail?: string;
}) {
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
        {open && detail && <span> {detail}</span>}
      </span>
    </span>
  );
}
