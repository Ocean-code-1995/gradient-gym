import { useState, useRef } from "react";
export const stages = [
  "Model",
  "Data",
  "Training",
  "Compute",
  "Review",
] as const;
export type Step = (typeof stages)[number];
/** Steps are view state. Moving between them never dispatches or rewrites a recipe. */
export function useTrainingNavigation() {
  const [step, set] = useState<Step>("Model");
  const heading = useRef<HTMLHeadingElement>(null);
  function go(next: Step) {
    set(next);
    requestAnimationFrame(() => {
      heading.current?.focus();
      heading.current?.scrollIntoView?.({ block: "start" });
    });
  }
  return { step, go, heading };
}
