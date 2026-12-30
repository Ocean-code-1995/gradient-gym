import type { Run } from "../../../api/client";

type Remote = NonNullable<Run["remote"]>;
const operations = [
  ["dataset_loading", "Loading dataset", "Split tasks"],
  ["dataset_split", "Splitting tasks", "Tokenize examples"],
  ["tokenization", "Tokenizing examples", "Initialize model"],
  ["tokenizer_loading", "Loading tokenizer", "Load weights"],
  ["weight_loading", "Loading model weights", "Apply weight policy"],
  ["selection_application", "Applying weight policy", "Initialize trainer"],
  ["trainer_initialization", "Initializing trainer", "Check gradients"],
  ["gradient_preflight", "Checking gradients", "Verify optimizer"],
  ["weight_sampling", "Sampling weights", "Verify optimizer"],
  ["optimizer_verification", "Verifying optimizer", "Train"],
  ["optimization", "Training", "Verify weight updates"],
  ["validation", "Validating", "Resume training or verify updates"],
  ["update_verification", "Verifying weight updates", "Serialize model"],
  ["adapter_save", "Saving adapter", "Reload adapter"],
  ["adapter_reload", "Verifying adapter", "Merge checkpoint"],
  ["adapter_merge", "Merging standalone model", "Verify standalone model"],
  ["serialization", "Serializing model", "Upload checkpoint"],
  [
    "checkpoint_upload",
    "Uploading private checkpoint",
    "Verify uploaded checkpoint",
  ],
  ["checkpoint_reload", "Verifying uploaded checkpoint", "Finalize experiment"],
] as const;

export function duration(seconds?: number) {
  if (seconds == null || seconds < 0) return "—";
  return [Math.floor(seconds / 60), Math.floor(seconds % 60)]
    .map((n) => String(n).padStart(2, "0"))
    .join(":");
}

/** Derive the latest confirmed operation without promoting provider completion to success. */
export function overview(
  remote: Remote,
  status: string,
  events: Run["events"],
  validation: boolean,
) {
  const { submitted_at, started_at, finished_at, state } = remote;
  const end =
    started_at ??
    finished_at ??
    (state === "SCHEDULING" ? remote.observed : undefined);
  const queue = duration(
    end != null && submitted_at != null ? end - submitted_at : undefined,
  );
  const rows = events.filter((e) =>
    ["training", "preflight", "probe"].includes(e.stage),
  );
  const recent = [...rows].reverse();
  const history = rows.flatMap((e) => {
    const op = operations.find(([name]) => e.kind?.startsWith(name + "_"));
    if (!op) return [];
    const result = e.kind?.endsWith("_failed")
      ? "Failed"
      : e.kind?.endsWith("_completed")
        ? "Done"
        : "Started";
    return [{ id: e.id, op, result, seconds: e.duration_s }];
  });
  const latest = history.at(-1);
  const failed = [...history].reverse().find((h) => h.result === "Failed");
  const metric = recent.find((e) => e.stage === "training" && e.step != null);
  const step = metric?.step;
  const total = metric?.total ?? remote.effective?.max_steps;
  const cadence = remote.effective?.eval_steps;
  const nextEval =
    validation && cadence && step != null && total && step < total
      ? Math.min(total, (Math.floor(step / cadence) + 1) * cadence)
      : undefined;
  const pending = remote.reason === "hardware_pending";
  function current(): [string, string] {
    if (status === "succeeded")
      return ["Training complete", "Checkpoint verified"];
    if (status === "cancelled" || state === "CANCELED")
      return ["Cancelled", "No further updates expected"];
    if (state === "DELETED")
      return ["Provider job deleted", "Inspect provider history"];
    if (status === "failed" || state === "ERROR" || failed)
      return [
        failed ? "Failed: " + failed.op[1] : "Training failed",
        "Inspect execution details or open HF job",
      ];
    if (state === "COMPLETED")
      return ["Finalizing experiment", "Checking results and checkpoint"];
    if (remote.cancel_pending)
      return ["Cancellation requested", "Waiting for provider confirmation"];
    if (state === "SCHEDULING")
      return pending
        ? [
            "Waiting for requested hardware",
            "Hugging Face will start the job when capacity becomes available. Start time unknown.",
          ]
        : ["Scheduling", "Waiting for provider allocation"];
    if (state !== "RUNNING")
      return [state, "Waiting for confirmation · do not resubmit"];
    if (latest?.result === "Started")
      return [
        latest.op[1],
        latest.op[0] === "optimization" && nextEval
          ? "Next validation: step " + nextEval
          : "Next: " + latest.op[2],
      ];
    if (latest?.op[0] === "validation" || (!latest && metric))
      return [
        "Training",
        nextEval
          ? "Next validation: step " + nextEval
          : "Waiting for next worker report",
      ];
    if (latest) return [latest.op[1] + " · done", "Next: " + latest.op[2]];
    if (rows.length)
      return ["Worker initialized", "Waiting for next worker report"];
    if (remote.environment === "started")
      return ["Setting up environment", "Next: initialize worker"];
    return [
      remote.environment === "ready" ? "Environment ready" : "Running",
      "Waiting for first worker report",
    ];
  }
  const [title, next] = current();
  return {
    queue,
    history,
    title,
    next,
    step,
    total,
    train: recent.find((e) => e.loss != null),
    valid: recent.find((e) => e.eval_loss != null),
    device: recent.find((e) => e.device),
  };
}
