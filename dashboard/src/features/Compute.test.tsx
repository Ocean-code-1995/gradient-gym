import { RunOverview } from "./compute/monitoring/RunOverview";
import { JobLogs } from "./compute/monitoring/JobLogs";
import { hourlyRate } from "./compute/ReviewedWeights";
import { useMonitor } from "./compute/useMonitor";
import { lossSeries } from "../charts/lossSeries";
import { historySnapshot, reconcile } from "./runs/events";
// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  act,
  cleanup,
  fireEvent,
  render,
  renderHook,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { useRun } from "./runs/useRun";
import { type Run } from "../api/client";
import { RemoteRun } from "./compute/RemoteRun";
import { Compute } from "./Compute";
import { Results } from "./Results";

vi.mock("../charts/Loss", () => ({ Loss: () => null }));
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function wrapper() {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return ({ children }: { children: React.ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  );
}
const config: Run["recipe"] = {
  execution: {
    provider: "huggingface",
    device: "auto",
    require_gpu: true,
    training: { hardware: "a100-large", timeout: "30m" },
    evaluation: { hardware: "l4x1", timeout: "1h" },
    budget: { max_estimated_cost_usd: 3 },
  },
  evaluation: { protocol: "hf_training_agents_fundamentals" },
  experiment: { name: "test", tags: [], seed: 42, run_name: null },
  model: { name: "Qwen/Qwen3-1.7B" },
  artifacts: {
    output_dir: null,
    model: null,
    save: { checkpoints: true, prepared_dataset: false },
  },
  data: { dataset: "test", split: { validation: 0.1 } },
  training: {
    learning_rate: 0.001,
    epochs: 2,
    loss: { name: "nll" },
    batch: { per_device: 1, gradient_accumulation_steps: 16 },
  },
};
function record(id: string): Run {
  return {
    id,
    recipe: config,
    actions: {
      resume: "Remote job",
      evaluate: "Remote job",
      fresh: "Remote job",
    },
    profile: "quick",
    action: "training",
    created: "",
    label: "",
    method: "sft",
    tags: [],
    source: null,
    protocol: null,
    score: null,
    seconds: null,
    device: null,
    status: "running",
    stage: "training",
    name: "",
    time: "",
    candidate: false,
    prepared: false,
    remote: {
      account: "test",
      job_id: "123",
      state: "RUNNING",
      cancel_pending: false,
      released: false,
      repo: null,
      stage: "training",
      sku: "a100-large",
      gpu: "A100",
      minutes: 30,
      hourly: 2,
      exposure: 1,
      bucket: "private",
    },
    events: [
      { run_id: id, id: 1, stage: "training", version: 1, step: 2, loss: 0.3 },
    ],
  };
}
it("separates queue, stale sync, validation and publication from completion", () => {
  const run = record("progress");
  const r = run.remote;
  if (!r) throw Error("missing remote");
  run.events = [];
  Object.assign(r, {
    state: "SCHEDULING",
    reason: "hardware_pending",
    submitted_at: 1000,
    observed: 1203,
  });
  const view = () => (
    <RunOverview
      run={run}
      active={run.status === "running"}
      interrupted={false}
    />
  );
  const ui = render(view());
  screen.getByText(/Waiting for requested hardware/);
  screen.getByText("Queue 03:23");
  screen.getByText(/Stale/);
  Object.assign(r, {
    state: "RUNNING",
    started_at: 1203,
    observed: Date.now() / 1000,
    effective: { max_steps: 10, eval_steps: 2 },
  });
  ui.rerender(view());
  screen.getByText("Waiting for first worker report");
  const emit = (kind: string) =>
    run.events.push({
      run_id: run.id,
      version: 1,
      stage: "training",
      id: run.events.length + 1,
      kind,
    });
  emit("weight_loading_started");
  ui.rerender(view());
  expect(screen.getByRole("status").textContent).toContain(
    "Loading model weights",
  );
  emit("optimization_started");
  run.events.push(
    {
      run_id: run.id,
      version: 1,
      id: 3,
      stage: "training",
      step: 4,
      eval_loss: 0,
    },
    {
      run_id: run.id,
      version: 1,
      id: 4,
      stage: "training",
      step: 6,
      loss: 0.2,
    },
  );
  ui.rerender(view());
  screen.getByText("Next validation: step 8");
  screen.getByText("Validation 0.0000 @ 4");
  expect(screen.getByRole("progressbar").getAttribute("value")).toBe("6");
  emit("validation_first_batch");
  ui.rerender(view());
  expect(screen.getByRole("status").textContent).toBe("Validating");
  emit("validation_completed");
  emit("optimization_completed");
  emit("checkpoint_upload_started");
  ui.rerender(view());
  expect(screen.getByRole("status").textContent).toContain("Uploading");
  r.cancel_pending = true;
  ui.rerender(view());
  screen.getByText("Cancellation requested");
  r.state = "COMPLETED";
  ui.rerender(view());
  screen.getByText("Finalizing experiment");
  run.status = "failed";
  emit("checkpoint_upload_failed");
  ui.rerender(view());
  screen.getByText(/Failed: Uploading/);
});
it("filters safe diagnostics and copies only visible lines", async () => {
  const writeText = vi.fn();
  Object.defineProperty(navigator, "clipboard", {
    configurable: true,
    value: { writeText },
  });
  const live = {
    unavailable: false,
    truncated: true,
    entries: [
      { level: "info" as const, message: "Environment ready" },
      { level: "error" as const, message: "Upload failed" },
    ],
  };
  render(
    <JobLogs
      active
      token="x"
      id="a"
      live={live}
      error={false}
      retry={vi.fn()}
    />,
    { wrapper: wrapper() },
  );
  fireEvent.change(screen.getByLabelText("Severity"), {
    target: { value: "error" },
  });
  fireEvent.click(screen.getByText("Copy logs"));
  await screen.findByText("Copied");
  expect(writeText).toHaveBeenCalledWith("—  ERROR  Upload failed");
  fireEvent.change(screen.getByLabelText("Search messages"), {
    target: { value: "nothing" },
  });
  screen.getByText("No matches");
  fireEvent.click(screen.getByLabelText("Auto-scroll"));
  fireEvent.click(screen.getByText("Jump to latest"));
  Reflect.deleteProperty(navigator, "clipboard");
});
class Stream {
  static all: Stream[] = [];
  close = vi.fn();
  onerror = () => {};
  onopen = () => {};
  onmessage = (_event: { data: string }) => {};
  constructor(readonly url: string) {
    Stream.all.push(this);
  }
}
it("resumes from history, ignores duplicates and late callbacks, and reloads gaps", async () => {
  Stream.all = [];
  vi.stubGlobal("EventSource", Stream);
  const a = record("a"),
    b = record("b");
  const fetchRun = vi.fn(async (url: string) =>
    Response.json(url.includes("/a?") ? a : b),
  );
  vi.stubGlobal("fetch", fetchRun);
  const hook = renderHook((key: string) => useRun(key), {
    initialProps: "a",
    wrapper: wrapper(),
  });
  await waitFor(() => expect(Stream.all).toHaveLength(1));
  const [first] = Stream.all;
  if (!first) throw Error("stream not opened");
  expect(first.url).toContain("after=1");
  const point = {
    run_id: "a",
    version: 1,
    id: 2,
    stage: "training",
    step: 2,
    eval_loss: 0,
  };
  const send = (stream: Stream, row: unknown) =>
    stream.onmessage({ data: JSON.stringify(row) });
  act(() => {
    send(first, point);
    send(first, point);
  });
  await waitFor(() => expect(hook.result.current.data?.events).toHaveLength(2));
  expect(hook.result.current.data?.events[1]?.eval_loss).toBe(0);
  act(() => first.onerror());
  await waitFor(() => expect(hook.result.current.stale).toBe(true));
  act(() => first.onopen());
  hook.rerender("b");
  await waitFor(() => expect(Stream.all).toHaveLength(2));
  expect(first.close).toHaveBeenCalled();
  act(() => {
    first.onerror();
    send(first, { ...point, id: 3 });
  });
  expect(hook.result.current.stale).toBe(false);
  const second = Stream.all[1];
  if (!second) throw Error("missing second stream");
  const validation = { ...point, run_id: "b" };
  b.events.push({ ...validation, version: 1 });
  act(() => send(second, { ...validation, id: 3 }));
  await waitFor(() =>
    expect(hook.result.current.data?.events).toEqual(b.events),
  );
  act(() => send(second, { ...validation, id: 3, version: 99 }));
  await waitFor(() => expect(second.close).toHaveBeenCalled());
  expect(hook.result.current.data?.id).toBe("b");
  hook.unmount();
});

it("shows sync and cancellation errors without reporting a stopped job", async () => {
  vi.stubGlobal("fetch", async () => new Response("Offline", { status: 502 }));
  const run = record("a");
  render(
    <>
      <RemoteRun run={run} active token="x" open={vi.fn()} />
      <Results
        run={run}
        active
        theme="dark"
        token="x"
        resume={vi.fn()}
        retest={vi.fn()}
      />
    </>,
    { wrapper: wrapper() },
  );
  await screen.findByText(/Sync interrupted/);
  fireEvent.click(screen.getByText("Cancel job"));
  await screen.findByText("Error: Offline");
  expect(screen.queryByText("Cancellation requested")).toBeNull();
  expect(screen.getAllByText("—").length).toBeGreaterThan(0);
});

it.each([true, false])(
  "requires fresh approval after expiration or repricing (expired: %s)",
  async (expired) => {
    const now = Math.floor(Date.now() / 1000);
    const start = vi.fn();
    vi.stubGlobal("fetch", async (url: string, options: RequestInit) => {
      if (url.includes("/catalog"))
        return Response.json({
          huggingface: {
            account: "test",
            credits: 10,
            observed: now,
            offers: [],
          },
        });
      if (url.includes("/review"))
        return Response.json({
          account: "test",
          credits: 10,
          sku: "a100-large",
          hourly: 2.5,
          minutes: 30,
          estimate: null,
          exposure: 1,
          bucket: "private",
          bytes: 300,
          bundle_files: [],
          approval: "test",
          key: JSON.parse(String(options.body)).key,
          profile: "quick",
          source: null,
          effective: {
            version: 1,
            profile: "quick",
            train_groups: 16,
            validation_groups: 8,
            max_steps: 10,
            eval_steps: 3,
            attempts: 1,
          },
          sha256: "digest",
          expires: now + (expired ? -1 : 300),
          stage: "training",
          repo: null,
          recipe: {
            ...config,
            training: {
              ...config.training,
              selection: expired
                ? { strategy: "full" }
                : {
                    strategy: "saved",
                    id: "98df4ca1" + "0".repeat(56),
                    policy: { strategy: "spectrum", top_percent: 25 },
                    trainable: 265682944,
                    total: 596049920,
                  },
            },
          },
          image: "img",
        });
      start();
      return new Response("Quote or inputs changed. Review again.", {
        status: 400,
      });
    });
    render(
      <Compute
        config={{
          ...config,
          artifacts: {
            ...config.artifacts,
            model: { repository: "test/empty", visibility: "private" },
          },
        }}
        profile="quick"
        token="x"
        open={vi.fn()}
      />,
      { wrapper: wrapper() },
    );
    const review = screen.getByText("Review training cost");
    await waitFor(() => expect(review.hasAttribute("disabled")).toBe(false));
    fireEvent.click(review);
    const confirm = await screen.findByText("Submit training job · paid");
    expect(screen.getByText(/validation every 3 updates/)).toBeTruthy();
    expect(screen.getByText("$2.50/h")).toBeTruthy();
    if (expired) expect(screen.getByText(/Full weights/)).toBeTruthy();
    else {
      expect(screen.getByText(/Spectrum · top 25%/)).toBeTruthy();
      expect(screen.getByText("98df4ca1")).toBeTruthy();
      expect(
        screen.getByText(/265,682,944 of 596,049,920 trainable · 44.6%/),
      ).toBeTruthy();
    }
    fireEvent.click(confirm);
    await screen.findByRole("alert");
    expect(!confirm.isConnected || confirm.hasAttribute("disabled")).toBe(true);
    expect(start).toHaveBeenCalledTimes(expired ? 0 : 1);
  },
);

it("uses verified actions instead of file presence for saved runs", () => {
  const run = record("local");
  delete run.remote;
  run.status = "succeeded";
  run.action = "run";
  run.candidate = true;
  run.prepared = true;
  run.actions = {
    resume: null,
    evaluate: "Changed weights",
    fresh: "Changed weights",
  };
  const resume = vi.fn(),
    retest = vi.fn();
  const view = () => (
    <Results
      run={run}
      active={false}
      theme="dark"
      token="x"
      resume={resume}
      retest={retest}
    />
  );
  const { rerender } = render(view(), { wrapper: wrapper() });
  fireEvent.click(screen.getByText("Train from prepared data"));
  expect(resume).toHaveBeenCalledOnce();
  expect(screen.queryByText("Evaluate saved weights")).toBeNull();
  expect(screen.queryByText("Refresh both models")).toBeNull();
  expect(screen.getByText(/Changed weights/)).toBeTruthy();
  run.actions = { resume: null, evaluate: null, fresh: null };
  rerender(view());
  fireEvent.click(screen.getByText("Evaluate saved weights"));
  fireEvent.click(screen.getByText("Refresh both models"));
  expect(retest.mock.calls).toEqual([[false], [true]]);
});
it("reconnects from recovered history and closes malformed streams", async () => {
  Stream.all = [];
  vi.stubGlobal("EventSource", Stream);
  const snapshot = record("a");
  vi.stubGlobal("fetch", async () => Response.json(snapshot));
  const hook = renderHook(() => useRun("a"), { wrapper: wrapper() });
  await waitFor(() => expect(Stream.all).toHaveLength(1));
  const [first] = Stream.all;
  if (!first) throw Error("missing source");
  snapshot.events.push({
    id: 2,
    version: 1,
    run_id: "a",
    stage: "training",
    step: 3,
    loss: 0,
    eval_loss: 0.2,
  });
  act(() => first.onmessage({ data: "not-json" }));
  await waitFor(() => expect(Stream.all).toHaveLength(2), { timeout: 3000 });
  const second = Stream.all[1];
  if (!second) throw Error("missing reconnect");
  expect(second.url).toContain("after=2");
  expect(first.close).toHaveBeenCalledOnce();
  act(() => second.onopen());
  expect(hook.result.current.stale).toBe(false);
  act(() =>
    second.onmessage({
      data: JSON.stringify({ ...snapshot.events[1], id: 3, version: 99 }),
    }),
  );
  expect(second.close).toHaveBeenCalledOnce();
  expect(hook.result.current.stale).toBe(true);
  hook.unmount();
});

it("preserves a newer stream cursor when history returns late", () => {
  const old = record("a");
  const live = reconcile(
    old,
    JSON.stringify({
      id: 2,
      version: 1,
      run_id: "a",
      stage: "training",
      step: 2,
      eval_loss: 0,
    }),
  );
  if (!live) throw Error("expected an event");
  expect(historySnapshot("a", old, live).events).toEqual(live.events);
  expect(() => historySnapshot("b", live)).toThrow();
  expect(
    reconcile(
      live,
      JSON.stringify({ id: 3, run_id: "b", version: 1, stage: "training" }),
    ),
  ).toBeUndefined();
});
it("projects combined and sparse losses identically live and sealed", () => {
  const run = record("a");
  const row = { run_id: "a", version: 1 as const, stage: "training" };
  const updates = [
    { ...row, id: 2, step: 3, loss: 0, eval_loss: 0.2 },
    { ...row, id: 3, step: 4, loss: 0.1 },
    { ...row, id: 4, step: 4, eval_loss: 0 },
    { ...row, id: 5, stage: "base", step: 1, loss: 9 },
  ];
  let current = run;
  for (const e of updates) {
    const next = reconcile(current, JSON.stringify(e));
    if (!next) throw Error("event rejected");
    current = next;
  }
  const sealed = historySnapshot(
    "a",
    { ...run, status: "succeeded", events: [...run.events, ...updates] },
    current,
  );
  const expected = {
    train: [
      [2, 0.3],
      [3, 0],
      [4, 0.1],
    ],
    validation: [
      [3, 0.2],
      [4, 0],
    ],
  };
  expect(lossSeries(current.events)).toEqual(expected);
  expect(lossSeries(sealed.events)).toEqual(expected);
});
it("keeps a delayed Jobs poll scoped to the previous run", async () => {
  let resolve: (value: Response) => void = () => {};
  const late = new Promise<Response>((done) => {
    resolve = done;
  });
  const fetch = vi.fn(async (url: string) =>
    url.includes("/a/sync") ? late : Response.json({ state: "RUNNING" }),
  );
  vi.stubGlobal("fetch", fetch);
  const hook = renderHook(
    (id: string) => useMonitor(record(id), true, "token"),
    { initialProps: "a", wrapper: wrapper() },
  );
  await waitFor(() => expect(fetch).toHaveBeenCalledOnce());
  hook.rerender("b");
  await waitFor(() => expect(hook.result.current.data?.state).toBe("RUNNING"));
  await act(async () => {
    resolve(Response.json({ state: "CANCELED" }));
    await late;
  });
  expect(hook.result.current.data?.state).toBe("RUNNING");
  expect(fetch).toHaveBeenCalledTimes(2);
});

it("preserves fractional-cent rates while dropping extra zeros", () => {
  expect(hourlyRate(0.79998)).toBe("$0.80/h");
  expect(hourlyRate(2.5)).toBe("$2.50/h");
  expect(hourlyRate(0.805)).toBe("$0.805/h");
});

it("shows the remote verification failure in the run alert", () => {
  const run = record("failed-run");
  run.status = "failed";
  run.error = "HF job ERROR during weight sampling; inspect provider logs";
  render(
    <Results
      run={run}
      active={false}
      theme="dark"
      token="x"
      resume={vi.fn()}
      retest={vi.fn()}
    />,
    { wrapper: wrapper() },
  );
  expect(screen.getByRole("alert").textContent).toBe(run.error);
});
it("blocks both cost actions when a catalog reports no credit", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () =>
      Response.json({
        huggingface: { account: "tester", credits: 0, observed: 1, offers: [] },
      }),
    ),
  );
  render(
    <Compute
      config={{
        ...config,
        artifacts: {
          ...config.artifacts,
          model: { repository: "tester/out", visibility: "private" },
        },
      }}
      profile="quick"
      token="test"
      open={vi.fn()}
    />,
    { wrapper: wrapper() },
  );
  await screen.findByText(/No credits available/);
  for (const label of ["Review 5 min probe", "Review training cost"])
    expect(screen.getByText(label).hasAttribute("disabled")).toBe(true);
});

it("preserves validation before the first optimizer step", () => {
  expect(
    lossSeries([
      {
        run_id: "a",
        version: 1,
        id: 1,
        stage: "training",
        step: 0,
        eval_loss: 0,
      },
    ]),
  ).toEqual({ train: [], validation: [[0, 0]] });
});
