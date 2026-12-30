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
      // Suppress conversion noise within half a hundredth of a cent.
      maximumFractionDigits:
        rate >= 0.01 && Math.abs(rate - Math.round(rate * 100) / 100) < 0.00005
          ? 2
          : 8,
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
  if (selection.strategy === "lora")
    return (
      <div>
        <strong>
          LoRA · rank {selection.rank} · α {selection.alpha} · dropout{" "}
          {selection.dropout}
        </strong>
        <p>
          {selection.fingerprint
            ? "Reviewed " + selection.fingerprint.slice(0, 10)
            : "Apply placement in Model before review"}
        </p>
        <p>Reusable adapter + standalone merged checkpoint</p>
        <details>
          <summary>Inspect targets</summary>
          <pre>{JSON.stringify(selection.targets, null, 2)}</pre>
        </details>
      </div>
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
