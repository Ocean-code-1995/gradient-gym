import { MatrixExplorer } from "../strategies/lora/MatrixExplorer";
import { adapter } from "../strategies/lora/contract";
import { StrategySelector } from "../strategies/StrategySelector";
import { StartingWeights } from "../../experiments/StartingWeights";
import type { ComponentProps } from "react";
import { saved } from "../../useEditor";
import type { Named } from "../../Selections";
type Props = ComponentProps<typeof StartingWeights> & {
  items: Named[];
  loading: boolean;
  error: boolean;
};
/** Keep source and trainable mask tied to the same revision. */
export function ModelStep(props: Props) {
  const { config, items, loading, error } = props;
  const lora = adapter.safeParse(config.training.selection).data;
  const mask = saved.safeParse(config.training.selection).data;
  const stored = items.find((s) => s.id === mask?.id);
  return (
    <>
      <StrategySelector {...props} />
      <section>
        <StartingWeights {...props} />
        {lora && <MatrixExplorer {...props} value={lora} />}
        {mask && (
          <>
            <p>
              {mask.model} · {mask.revision} · {mask.trainable.toLocaleString()}{" "}
              / {mask.total.toLocaleString()} parameters
            </p>
            {mask.policy.top_percent != null && (
              <p>
                Policy: top {String(mask.policy.top_percent)}% of ranked
                matrices. Parameter share depends on matrix sizes and included
                weights.
              </p>
            )}
            {mask.policy.match_selection_id != null && (
              <p>
                Matched to {String(mask.policy.match_selection_id)} · only this
                control will run.
              </p>
            )}
            {!loading && !error && (!stored || stored.label?.archived) && (
              <p role="alert">
                Selection missing or archived in this root. Choose an active
                selection.
              </p>
            )}
            {(mask.model !== config.model.name ||
              mask.revision !== config.model.revision) && (
              <p role="alert">
                Selection revision mismatch. Choose matching starting weights.
              </p>
            )}
          </>
        )}
      </section>
    </>
  );
}
