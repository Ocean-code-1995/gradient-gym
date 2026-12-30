export type Portions = { train: number; validation: number; test: number };
export type Part = keyof Portions;
export const parts = ["train", "validation", "test"] as const;
export const labels = {
  train: "Training",
  validation: "Validation",
  test: "Test",
};
export const percent = (v: number) => Number((100 * v).toFixed(10));
export const fraction = (p: number) => Number((p / 100).toFixed(12));
/** Keep the opposite endpoint untouched, including fractional YAML values. */
export function edit(
  s: Portions,
  part: Part,
  p: number,
  quick: boolean,
): Portions | undefined {
  const next = { ...s, [part]: fraction(p) };
  const other = part === "validation" ? "train" : "validation";
  next[other] = fraction(100 - p - percent(part === "test" ? s.train : s.test));
  if (
    !parts.every(
      (k) => Number.isFinite(next[k]) && next[k] >= 0 && next[k] <= 1,
    ) ||
    next.train <= 0 ||
    (quick && !next.validation)
  )
    return;
  return next;
}
export type Boundary = "train" | "test";
export function limits(s: Portions, b: Boundary, quick: boolean) {
  const gap = quick ? 1 : 0;
  return b === "train"
    ? { min: 1, max: percent(1 - s.test) - gap }
    : { min: percent(s.train) + gap, max: 100 };
}
export function move(s: Portions, b: Boundary, p: number, quick: boolean) {
  const { min, max } = limits(s, b, quick);
  if (max < min) return;
  const value = Math.min(max, Math.max(min, p));
  return edit(s, b, b === "train" ? value : 100 - value, quick);
}
export function nearest(s: Portions, p: number, last: Boundary): Boundary {
  const delta =
    Math.abs(p - percent(s.train)) - Math.abs(p - percent(1 - s.test));
  return Math.abs(delta) < 1e-9 ? last : delta < 0 ? "train" : "test";
}
