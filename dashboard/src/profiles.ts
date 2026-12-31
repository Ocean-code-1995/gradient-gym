import { z } from "zod";

const limit = z.number().int().positive().nullable();
/** Validate versioned execution limits resolved by Python for the selected profile. */
export const effectiveProfile = z.object({
  version: z.union([z.literal(1), z.literal(2)]),
  advisory: z
    .object({
      version: z.literal(1),
      value: z.number(),
      reference: z.number(),
      multiplier: z.number(),
      reason: z.string(),
    })
    .nullish(),
  profile: z.enum(["quick", "development", "smoke"]),
  train_groups: limit,
  validation_groups: limit,
  max_steps: limit,
  eval_steps: limit,
  attempts: z.number().int().nonnegative(),
});

/** Describe the reviewed limits relevant to this action without resolving defaults. */
export function profileSummary(
  p: z.infer<typeof effectiveProfile>,
  action: string,
) {
  const parts: string[] = [];
  if (p.profile !== "smoke")
    parts.push(
      p.train_groups === null
        ? "All grouped tasks"
        : p.train_groups +
            " training groups · " +
            p.validation_groups +
            " validation groups",
    );
  if (["run", "training", "resume"].includes(action)) {
    if (p.advisory) parts.push(rateMessage(p.advisory));
    if (p.version === 2 && p.attempts && p.profile !== "smoke")
      parts.push("Before training: one extra validation pass");
    parts.push(
      p.max_steps === null ? "Epoch-based training" : p.max_steps + " updates",
    );
    parts.push(
      p.eval_steps !== null
        ? "validation every " +
            p.eval_steps +
            " updates" +
            (p.max_steps === null || p.max_steps % p.eval_steps
              ? " and at finish"
              : "")
        : p.attempts
          ? p.version === 2
            ? "validation at finish"
            : "final validation only"
          : "no validation",
    );
  }
  if (p.attempts && !["training", "prepare", "validate"].includes(action))
    parts.push(
      p.attempts + (p.attempts === 1 ? " attempt" : " attempts") + " per task",
    );
  return parts.join(" · ");
}

export type Advisory = NonNullable<
  z.infer<typeof effectiveProfile>["advisory"]
>;
/** Use the server policy in both draft and approval text. */
export function rateMessage(a: Advisory) {
  return (
    "Learning rate " +
    a.value +
    " is " +
    Number(a.multiplier.toPrecision(5)) +
    "× the reference " +
    a.reference +
    ". " +
    a.reason
  );
}
