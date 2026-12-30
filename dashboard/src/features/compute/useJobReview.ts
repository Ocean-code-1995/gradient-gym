import { design, type Pair } from "../evaluation/workspace/ModelPicker";
import { trainingSnapshot } from "../training/identity/runNaming";
import { useLayoutEffect, useState, useRef } from "react";
import { z } from "zod";
import { api, rootID, HttpError, type Recipe } from "../../api/client";
import { quote } from "../jobsTransport";
import { reserve, clear, usePending } from "./PendingAttempt";

/** Extract the server's preflight explanation without changing submission errors. */
export function reviewMessage(error: unknown): string {
  if (!(error instanceof HttpError)) return String(error);
  try {
    const result = z
      .object({ detail: z.string() })
      .safeParse(JSON.parse(error.message));
    return result.success
      ? result.data.detail
      : "Review failed (HTTP " + error.status + "). Check your settings.";
  } catch {
    return error.message;
  }
}

type Stage = "evaluation" | "training" | "probe";
type Request = {
  benchmark?: Pair | undefined;
  stage: Stage;
  recipe: Recipe;
  profile: string;
  source: string | null;
  key: string;
  issued: number;
};
const localQuote = z.object({
  key: z.string(),
  approval: z.string(),
  expires: z.number(),
  design,
});
type Reviewed = {
  request: Request;
  plan: z.infer<typeof quote> | z.infer<typeof localQuote>;
};

/**
 * Keep preview separate from paid confirmation. Draft changes invalidate the
 * quote and suppress late replies; they do not cancel an already sent request.
 * Confirmation reserves the request key before submission. An uncertain result
 * keeps that key pending until the attempt can be reconciled.
 */
export function useJobReview(
  config: Recipe,
  profile: string,
  source: string | undefined,
  generation: number,
  token: string,
  open: (key: string) => void,
  benchmark?: Pair,
) {
  const local = !!benchmark && config.execution.provider === "local";
  const pending = usePending();
  const [review, set] = useState<Reviewed>();
  const [error, warn] = useState("");
  const [phase, update] = useState<"review" | "start">();
  const version = useRef(0);
  const lock = useRef(false);
  const identity = JSON.stringify([
    rootID,
    profile,
    source,
    generation,
    benchmark,
    config,
  ]);
  function reset() {
    version.current++;
    set(undefined);
    warn("");
    update(undefined);
  }
  useLayoutEffect(() => {
    reset();
    return () => {
      version.current++;
    };
  }, [identity]);
  const deadline = review?.plan.expires;
  const [expired, expire] = useState(false);
  useLayoutEffect(() => {
    expire(false);
    if (!deadline) return;
    const timer = setTimeout(
      () => expire(true),
      Math.max(0, deadline * 1000 - Date.now()),
    );
    return () => clearTimeout(timer);
  }, [deadline]);
  async function preview(stage: Stage) {
    if (pending || lock.current) return;
    reset();
    const current = version.current;
    update("review");
    const request: Request = {
      stage,
      benchmark,
      recipe: stage === "training" ? trainingSnapshot(config) : config,
      profile,
      source: source ?? null,
      key: crypto.randomUUID().replaceAll("-", ""),
      issued: Math.floor(Date.now() / 1000),
    };
    try {
      const plan = local
        ? await api("benchmark/local-review", localQuote, request, token)
        : await api("jobs/review", quote, request, token);
      if (
        plan.key !== request.key ||
        !!benchmark !== !!plan.design ||
        ("stage" in plan &&
          (plan.stage !== stage ||
            plan.source !== request.source ||
            plan.profile !== profile))
      )
        throw Error("Quote does not match this request.");
      if (current === version.current) set({ request, plan });
    } catch (e) {
      if (current === version.current) warn(reviewMessage(e));
    } finally {
      if (current === version.current) update(undefined);
    }
  }
  async function confirm() {
    if (!review || lock.current || phase || pending) return;
    const { request, plan } = review;
    if (Date.now() >= plan.expires * 1000) {
      expire(true);
      return;
    }
    const current = version.current;
    lock.current = true;
    update("start");
    try {
      reserve(request.key);
      await api(
        local ? "benchmark/local-start" : "jobs/start",
        z.object({ id: z.literal(request.key) }),
        { request, approval: plan.approval },
        token,
      );
      clear(request.key);
      if (current === version.current) open(request.key);
    } catch (e) {
      if (e instanceof HttpError && [400, 403, 422].includes(e.status))
        clear(request.key);
      if (current === version.current) warn(String(e));
    } finally {
      lock.current = false;
      if (current === version.current) {
        update(undefined);
        set(undefined);
      }
    }
  }
  return {
    plan: review?.plan,
    expired: expired || (!!deadline && Date.now() >= deadline * 1000),
    busy: !!phase || !!pending,
    phase,
    error,
    preview,
    confirm,
    reset,
  };
}
