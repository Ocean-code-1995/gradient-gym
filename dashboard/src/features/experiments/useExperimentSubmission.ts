import { useRef, useState } from "react";
import { z } from "zod";
import { api, recipe, type Recipe } from "../../api/client";
import { effectiveProfile } from "../../profiles";

type Review = {
  preview: string;
  effective: z.infer<typeof effectiveProfile>;
  cfg: Recipe;
  action: string;
  mode: string;
  key: string;
  source?: string;
};
/**
 * Preview local actions before starting the reviewed request. Doctor returns
 * diagnostics without creating a review. Invalidation ignores late responses
 * but does not interrupt a worker that has already started.
 */
export function useExperimentSubmission(
  token: string,
  open: (id: string) => void,
) {
  const [review, setReview] = useState<Review>();
  const [error, warn] = useState("");
  const [message, notify] = useState("");
  const [busy, wait] = useState(false);
  const epoch = useRef(0);
  function invalidate() {
    epoch.current++;
    setReview(undefined);
    notify("");
    warn("");
    wait(false);
  }
  async function check(
    action: string,
    cfg: Recipe,
    mode: string,
    source?: string,
  ) {
    invalidate();
    const version = epoch.current;
    wait(true);
    try {
      const resolved = await api("check", recipe, cfg, token);
      if (version !== epoch.current) return;
      if (action === "doctor") {
        const result = await api(
          "doctor",
          z.record(z.string(), z.string()),
          resolved,
          token,
        );
        if (version === epoch.current) notify(JSON.stringify(result));
        return;
      }
      const key = crypto.randomUUID().replaceAll("-", "");
      const info = await api(
        "preview",
        z.object({
          path: z.string(),
          free: z.number(),
          warning: z.string(),
          effective: effectiveProfile,
        }),
        { recipe: resolved, profile: mode, key, action, source },
        token,
      );
      if (version === epoch.current)
        setReview({
          effective: info.effective,
          preview:
            info.path +
            " · " +
            (info.free / 2 ** 30).toFixed(1) +
            " GiB free " +
            info.warning,
          cfg: resolved,
          action,
          mode,
          key,
          ...(source ? { source } : {}),
        });
    } catch (e) {
      if (version === epoch.current) warn(String(e));
    } finally {
      if (version === epoch.current) wait(false);
    }
  }
  const submitting = useRef(false);
  async function start() {
    if (!review || busy || submitting.current) return;
    submitting.current = true;
    const version = epoch.current;
    wait(true);
    try {
      const { cfg, mode, preview: _preview, ...other } = review;
      const result = await api(
        "runs",
        z.object({ id: z.literal(review.key) }),
        { ...other, recipe: cfg, profile: mode },
        token,
      );
      if (version === epoch.current) open(result.id);
    } catch (e) {
      if (version === epoch.current) warn(String(e));
    } finally {
      submitting.current = false;
      if (version === epoch.current) wait(false);
    }
  }
  return { review, error, warn, message, busy, wait, invalidate, check, start };
}
