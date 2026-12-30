import type { z } from "zod";
import type { quote } from "../jobsTransport";

type Training = NonNullable<z.infer<typeof quote>["recipe"]["training"]>;
type Selection = NonNullable<Training["selection"]>;

/** Show cents for standard offers and preserve fractional-cent rates. */
export function hourlyRate(rate: number): string {
  return (
    "$" +
    rate.toLocaleString("en-US", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 8,
    }) +
    "/h"
  );
}

/** Distinguish the reviewed module policy from its actual parameter budget. */
export function ReviewedWeights({ selection }: { selection: Selection }) {
  if (selection.strategy === "full")
    return (
      <p>
        <strong>Full weights · 100% trainable</strong>
      </p>
    );
  const { policy, id, total, trainable } = selection;
  const label =
    policy.strategy === "spectrum"
      ? "Spectrum · top " + policy.top_percent + "%"
      : {
          random: "Random",
          custom: "Custom",
          block_range: "Block range",
          full: "Full weights",
        }[policy.strategy];
  return (
    <div aria-label="Reviewed weights" role="group">
      <strong>{label}</strong> · Selection{" "}
      <code title={id}>{id.slice(0, 8)}</code>
      <p>
        {trainable.toLocaleString("en-US")} of {total.toLocaleString("en-US")}{" "}
        trainable · {((trainable / total) * 100).toFixed(1)}%
      </p>
    </div>
  );
}
