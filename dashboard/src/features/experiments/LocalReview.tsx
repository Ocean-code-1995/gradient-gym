import YAML from "yaml";
import { profileSummary } from "../../profiles";
import type { useExperimentSubmission } from "./useExperimentSubmission";
export function LocalReview({
  submission,
}: {
  submission: ReturnType<typeof useExperimentSubmission>;
}) {
  const { review, busy, start } = submission;
  if (!review) return null;
  return (
    <section>
      <h2>
        Review · {review.mode} / {review.action}
      </h2>
      <p>
        {review.cfg.experiment.name} /{" "}
        {review.cfg.experiment.run_name || review.action} · Seed{" "}
        {review.cfg.experiment.seed} · {review.cfg.experiment.tags.join(", ")}
      </p>
      <p>
        {review.mode === "smoke"
          ? "Offline simulation. No GPU or model."
          : "Local execution only. May download public weights and datasets. Real runs require a GPU and Docker."}
      </p>
      {review.source && (
        <p>
          Source: {review.source} ·{" "}
          {review.action === "resume"
            ? "Starts training from the original base; reuses compatible baseline scores."
            : "Evaluation only, no training."}
        </p>
      )}
      <p>{profileSummary(review.effective, review.action)}</p>
      <p>UTC preview · time assigned at launch · size unknown</p>
      <code>{review.preview}</code>
      {(!review.cfg.artifacts.save.checkpoints ||
        !review.cfg.artifacts.save.prepared_dataset) && (
        <p>
          Reduced retention prevents later evaluation. Explicit prepare jobs
          keep prepared data.
        </p>
      )}
      <pre>{YAML.stringify(review.cfg)}</pre>
      <button onClick={submission.invalidate}>Back</button>
      <button className="primary" disabled={busy} onClick={() => void start()}>
        Confirm {review.action}
      </button>
    </section>
  );
}
