// @vitest-environment jsdom
import { afterEach, it, expect, vi } from "vitest";
import {
  act,
  cleanup,
  renderHook,
  render,
  screen,
  fireEvent,
} from "@testing-library/react";
import { useJobReview } from "./useJobReview";
import { PendingAttempt } from "./PendingAttempt";
import type { Recipe } from "../../api/client";

afterEach(() => {
  cleanup();
  sessionStorage.clear();
  vi.unstubAllGlobals();
});
const config: Recipe = {
  experiment: { name: "test", tags: [], seed: 42, run_name: null },
  execution: {
    provider: "huggingface",
    device: "auto",
    require_gpu: true,
    training: null,
    evaluation: { hardware: "l4x1", timeout: "1h" },
    budget: { max_estimated_cost_usd: 3 },
  },
  artifacts: {
    model: null,
    output_dir: null,
    save: { checkpoints: true, prepared_dataset: false },
  },
  evaluation: { protocol: "hf_training_agents_fundamentals" },
  model: { name: "Qwen/Qwen3-1.7B" },
  data: { dataset: "test", split: { validation: 0.1 } },
  training: {
    learning_rate: 0.001,
    epochs: 1,
    loss: { name: "nll" },
    batch: { per_device: 1, gradient_accumulation_steps: 1 },
  },
};
function quote(body: RequestInit) {
  return {
    ...JSON.parse(String(body.body)),
    account: "tester",
    credits: 10,
    sku: "l4x1",
    hourly: 1,
    minutes: 60,
    estimate: null,
    exposure: 1,
    bucket: "private",
    bytes: 1,
    bundle_files: [],
    approval: "opaque",
    sha256: "digest",
    expires: Date.now() / 1000 + 300,
    repo: null,
    image: "image",
  };
}

it("requires separate evaluation approval and recovers a lost start by key after reload", async () => {
  const open = vi.fn();
  const start = vi.fn();
  const review = vi.fn();
  vi.stubGlobal("fetch", async (url: string, body: RequestInit) => {
    if (url.includes("/review")) {
      review(JSON.parse(String(body.body)));
      return Response.json(quote(body));
    }
    if (url.includes("/start")) {
      start(JSON.parse(String(body.body)));
      throw Error("response lost");
    }
    return Response.json({ id: new URL(url).pathname.split("/").pop() });
  });
  const source = "a".repeat(32);
  const hook = renderHook(
    (id: string | undefined) =>
      useJobReview(config, "quick", id, 0, "token", open),
    { initialProps: undefined as string | undefined },
  );
  await act(() => hook.result.current.preview("probe"));
  hook.rerender(source);
  expect(hook.result.current.plan).toBeUndefined();
  await act(() => hook.result.current.confirm());
  expect(start).not.toHaveBeenCalled();
  await act(() => hook.result.current.preview("evaluation"));
  await act(async () => {
    await Promise.all([
      hook.result.current.confirm(),
      hook.result.current.confirm(),
    ]);
  });
  const request = review.mock.calls[1]?.[0];
  expect(request.stage).toBe("evaluation");
  expect(request.source).toBe(source);
  expect(start).toHaveBeenCalledWith({ request, approval: "opaque" });
  hook.unmount();
  render(<PendingAttempt open={open} />);
  fireEvent.click(await screen.findByText("Open existing run"));
  expect(open).toHaveBeenCalledWith(request.key);
  expect(start).toHaveBeenCalledOnce();
});

it("discards a delayed quote after a draft edit and rejects a foreign key", async () => {
  let release = () => {};
  const gate = new Promise<void>((resolve) => {
    release = resolve;
  });
  const fetch = vi.fn(async (_url: string, body: RequestInit) => {
    await gate;
    return Response.json(quote(body));
  });
  vi.stubGlobal("fetch", fetch);
  const hook = renderHook(
    (generation: number) =>
      useJobReview(config, "quick", undefined, generation, "token", vi.fn()),
    { initialProps: 0 },
  );
  let pending: Promise<void> | undefined;
  act(() => {
    pending = hook.result.current.preview("probe");
  });
  hook.rerender(1);
  await act(async () => {
    release();
    await pending;
  });
  expect(hook.result.current.plan).toBeUndefined();
  fetch.mockImplementationOnce(async (_, body) =>
    Response.json({ ...quote(body), key: "foreign" }),
  );
  await act(() => hook.result.current.preview("probe"));
  expect(hook.result.current.error).toMatch(/does not match/);
  expect(hook.result.current.plan).toBeUndefined();
});
