import { useState, useRef, useCallback, useLayoutEffect } from "react";
export const stages = [
  "Model",
  "Data",
  "Training",
  "Compute",
  "Review",
] as const;
export type Step = (typeof stages)[number];
/** Steps are view state. Moving between them never dispatches or rewrites a recipe. */
export function useTrainingNavigation(initial: Step) {
  const [step, set] = useState<Step>(initial);
  const heading = useRef<HTMLHeadingElement>(null);
  const go = useCallback((next: Step) => {
    set(next);
    requestAnimationFrame(() => {
      heading.current?.focus();
      heading.current?.scrollIntoView?.({ block: "start" });
    });
  }, []);
  useLayoutEffect(() => {
    if (initial !== "Model") go(initial);
  }, [initial, go]);
  return { step, go, heading };
}
