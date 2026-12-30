import { stages, type Step } from "./hooks/useTrainingNavigation";
export function TrainingNavigation({
  step,
  go,
  disabled,
}: {
  step: Step;
  go: (next: Step) => void;
  disabled: boolean;
}) {
  return (
    <nav aria-label="Training steps" className="steps">
      <ol>
        {stages.map((name, i) => (
          <li key={name}>
            <button
              aria-current={step === name ? "step" : undefined}
              disabled={disabled || name === "Review"}
              onClick={() => go(name)}
            >
              {i + 1} · {name}
            </button>
          </li>
        ))}
      </ol>
      {step !== "Review" && (
        <small>Review opens from Compute after checks pass.</small>
      )}
    </nav>
  );
}
