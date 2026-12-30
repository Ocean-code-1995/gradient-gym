import {
  freshRecipe,
  trainingSnapshot,
  suggestedRunName,
} from "../training/identity/runNaming";
import { selection } from "../jobsTransport";
import { ReviewStep } from "../training/steps/ReviewStep";
import { DraftBar } from "../Workspace";
// @vitest-environment jsdom
import {
  act,
  cleanup,
  fireEvent,
  render,
  renderHook,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { afterEach, it, expect, vi } from "vitest";
import { QueryClientProvider, QueryClient } from "@tanstack/react-query";
import YAML from "yaml";
import hf from "../../../../configs/experiments/mbpp-hf.yaml?raw";
import quick from "../../../../configs/experiments/mbpp-local-quick.yaml?raw";
import local from "../../../../configs/experiments/mbpp-sft.yaml?raw";
import { App } from "../../app/AppShell";
import { recipe } from "../../api/client";
import { useExperimentDraft } from "./useExperimentDraft";
import { useExperimentSubmission } from "./useExperimentSubmission";

vi.mock("../../charts/Loss", () => ({ Loss: () => null }));
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  sessionStorage.clear();
});

// A sparse response fixture for the fields read by setup. Python tests verify the actual defaults.
function normalized(text: string) {
  const raw = YAML.parse(text);
  return recipe.parse({
    ...raw,
    experiment: { tags: [], run_name: null, ...raw.experiment },
    execution: {
      budget: null,
      training: null,
      evaluation: null,
      ...raw.execution,
    },
    evaluation: raw.evaluation ?? null,
    artifacts: {
      output_dir: null,
      model: raw.artifacts?.model ?? null,
      save: {
        checkpoints: true,
        prepared_dataset: true,
        ...raw.artifacts?.save,
      },
    },
  });
}
const config = normalized(local);
function deferred() {
  let resolve: (value: Response) => void = () => {};
  const promise = new Promise<Response>((done) => {
    resolve = done;
  });
  return { promise, resolve };
}
it.each([local, quick, hf])(
  "sends the unexpanded YAML mapping to Python %#",
  async (text) => {
    const fetch = vi.fn(async (_url: string, _options: RequestInit) =>
      Response.json(normalized(text)),
    );
    vi.stubGlobal("fetch", fetch);
    const hook = renderHook(() => useExperimentDraft(config, "token", vi.fn()));
    act(() => hook.result.current.type(text));
    expect(hook.result.current.invalid).toBe(true);
    await act(() => hook.result.current.validate());
    expect(JSON.parse(String(fetch.mock.calls[0]?.[1].body))).toEqual(
      YAML.parse(text),
    );
    expect(hook.result.current.config).toEqual(normalized(text));
    expect(hook.result.current.invalid).toBe(false);
  },
);

it("keeps invalid text across late checks and rejects malformed normalized responses", async () => {
  const slow = deferred();
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockReturnValueOnce(slow.promise)
      .mockResolvedValueOnce(Response.json(YAML.parse(hf))),
  );
  const hook = renderHook(() => useExperimentDraft(config, "token", vi.fn()));
  act(() => hook.result.current.type(hf));
  let first: Promise<void> | undefined;
  act(() => {
    first = hook.result.current.validate();
  });
  expect(hook.result.current.pending).toBe(true);
  act(() => hook.result.current.type("bad: ["));
  await act(() => hook.result.current.validate());
  await act(async () => {
    slow.resolve(Response.json(normalized(hf)));
    await first;
  });
  expect(hook.result.current.yaml).toBe("bad: [");
  expect(hook.result.current.config).toEqual(config);
  act(() => hook.result.current.type(hf));
  await act(() => hook.result.current.validate());
  expect(hook.result.current.invalid).toBe(true);
  expect(hook.result.current.issue).toBeTruthy();
});

it("ignores stale preview replies after invalidation", async () => {
  const slow = deferred();
  const fetch = vi
    .fn()
    .mockResolvedValueOnce(Response.json(config))
    .mockReturnValueOnce(slow.promise);
  vi.stubGlobal("fetch", fetch);
  const hook = renderHook(() => useExperimentSubmission("token", vi.fn()));
  let first: Promise<void> | undefined;
  act(() => {
    first = hook.result.current.check("run", config, "quick");
  });
  await waitFor(() => expect(fetch).toHaveBeenCalledTimes(2));
  act(() => hook.result.current.invalidate());
  await act(async () => {
    slow.resolve(
      Response.json({
        path: "old",
        free: 100,
        warning: "",
        effective: {
          version: 1,
          profile: "quick",
          train_groups: 1,
          validation_groups: 1,
          max_steps: 1,
          eval_steps: 1,
          attempts: 1,
        },
      }),
    );
    await first;
  });
  expect(hook.result.current.review).toBeUndefined();
  expect(hook.result.current.error).toBe("");
});
it("imports HF execution choices, blocks stale starts and warns on root change", async () => {
  vi.stubGlobal("localStorage", { getItem: () => null, setItem: vi.fn() });
  const remote = normalized(hf);
  remote.execution.training = { hardware: "custom", timeout: "2h" };
  remote.execution.budget = { max_estimated_cost_usd: 7 };
  const confirm = vi.spyOn(window, "confirm").mockReturnValue(false);
  const start = vi.fn();
  vi.stubGlobal("fetch", async (url: string, opts: RequestInit) => {
    const path = new URL(url).pathname;
    if (path === "/api/session")
      return Response.json({
        recipe: config,
        remote_preset: normalized(hf),
        token: "token",
        roots: { default: "Local", custom: "Other" },
      });
    if (path === "/api/runs" || path === "/api/selections")
      return Response.json([]);
    if (path === "/api/builder")
      return Response.json({
        version: 2,
        models: ["Qwen/Qwen3-1.7B"],
        pending: [],
        deviations: [],
        issues: null,
        choices: ["sft"],
        schedule: {
          version: 1,
          profile: "quick",
          train_groups: 16,
          validation_groups: 8,
          max_steps: 10,
          eval_steps: 2,
          attempts: 1,
        },
        batch: 16,
      });
    if (path === "/api/check") return Response.json(remote);
    if (path === "/api/jobs/catalog")
      return Response.json({
        huggingface: {
          account: "tester",
          observed: 1,
          credits: 10,
          offers: [],
        },
      });
    if (path === "/api/jobs/review")
      return Response.json({
        ...JSON.parse(String(opts.body)),
        account: "tester",
        credits: 10,
        sku: "custom",
        hourly: 1,
        minutes: 5,
        estimate: null,
        exposure: 1,
        bucket: "private",
        bytes: 1,
        bundle_files: [],
        approval: "approved",
        sha256: "digest",
        expires: Date.now() / 1000 + 300,
        repo: null,
        image: "image",
      });
    start();
    throw Error(path);
  });
  render(
    <QueryClientProvider client={new QueryClient()}>
      <App />
    </QueryClientProvider>,
  );
  const editor = await screen.findByLabelText("Experiment YAML");
  fireEvent.change(editor, { target: { value: YAML.stringify(remote) } });
  fireEvent.blur(editor);
  fireEvent.click(await screen.findByText("4 · Compute"));
  const probe = await screen.findByText("Review 5 min probe");
  const label = screen.getByLabelText("Run name");
  fireEvent.change(label, { target: { value: "ranked seed 42" } });
  expect(screen.getByDisplayValue("ranked seed 42")).toBeTruthy();
  await waitFor(() => expect(probe.hasAttribute("disabled")).toBe(false));
  expect(screen.getByDisplayValue("120")).toBeTruthy();
  expect(screen.getByDisplayValue("7")).toBeTruthy();
  fireEvent.click(probe);
  await screen.findByText("Confirm paid probe");
  expect(screen.getByRole("heading", { name: "Review" })).toBeTruthy();
  fireEvent.click(screen.getByText("Back"));
  const budget = screen.getByLabelText(/Maximum timeout/);
  fireEvent.change(budget, { target: { value: "8" } });
  fireEvent.change(budget, { target: { value: "7" } });
  expect(screen.queryByText("Confirm paid probe")).toBeNull();
  fireEvent.click(screen.getByText("Review 5 min probe"));
  await screen.findByText("Confirm paid probe");
  fireEvent.change(editor, { target: { value: "invalid: [" } });
  expect(screen.queryByText("Confirm paid probe")).toBeNull();
  fireEvent.change(screen.getByLabelText(/Output root/), {
    target: { value: "custom" },
  });
  expect(confirm).toHaveBeenCalledOnce();
  expect(screen.getByDisplayValue("invalid: [")).toBeTruthy();
  expect(start).not.toHaveBeenCalled();
});
it("promotes the small Spectrum mask, switches to Quick and restores one unsubmitted draft", async () => {
  vi.stubGlobal("localStorage", { getItem: () => null, setItem: vi.fn() });
  vi.spyOn(window, "confirm").mockReturnValue(true);
  const s = {
    id: "a".repeat(64),
    model: "Qwen/Qwen3-0.6B",
    revision: "b".repeat(40),
    policy: { strategy: "spectrum", top_percent: 25 },
    trainable: 1,
    total: 2,
    names: ["weight"],
    mask: "abc",
    shapes: { weight: [1] },
    label: { name: "Small Spectrum", description: "", archived: false },
  };
  const records: unknown[] = [];
  const unexpected = vi.fn();
  vi.stubGlobal("fetch", async (url: string, opts: RequestInit) => {
    const path = new URL(url).pathname;
    if (path === "/api/session")
      return Response.json({
        recipe: config,
        remote_preset: normalized(hf),
        token: "token",
        roots: { default: "Local" },
      });
    if (path === "/api/selections") return Response.json([s]);
    if (
      path === "/api/benchmark/models" ||
      path === "/api/runs" ||
      path === "/api/models"
    )
      return Response.json([]);
    if (path === "/api/builder")
      return Response.json({
        version: 2,
        models: [s.model, "Qwen/Qwen3-1.7B"],
        choices: ["sft"],
        batch: 16,
        issues: {
          training: [],
          evaluation: [
            {
              field: "model.name",
              code: "baseline",
              reason: "Different baseline",
              remedy: "Train only",
            },
          ],
          probe: [],
        },
        pending: ["hardware"],
        deviations: ["model.name"],
        schedule: {
          version: 1,
          profile: "quick",
          train_groups: 16,
          validation_groups: 8,
          max_steps: 10,
          eval_steps: 2,
          attempts: 1,
        },
      });
    if (path === "/api/jobs/catalog")
      return Response.json({
        huggingface: {
          account: "tester",
          observed: 1,
          credits: 10,
          offers: [],
        },
      });
    if (path === "/api/jobs/destinations") {
      const repo = JSON.parse(String(opts.body)).repo;
      return Response.json(
        repo
          ? { account: "tester", repo, revision: "123" }
          : {
              account: "tester",
              items: [
                { repo: "tester/empty", status: "empty" },
                { repo: "tester/occupied", status: "occupied" },
              ],
            },
      );
    }
    if (path === "/api/drafts") {
      if (!opts?.body) return Response.json(records);
      const data = {
        ...JSON.parse(String(opts.body)),
        generation: 1,
        id: "d".repeat(32),
      };
      records.push(data);
      return Response.json(data);
    }
    unexpected(path);
    throw Error(path);
  });
  render(
    <QueryClientProvider client={new QueryClient()}>
      <App />
    </QueryClientProvider>,
  );
  fireEvent.click(await screen.findByRole("button", { name: "Selections" }));
  fireEvent.click(await screen.findByText(/Promote to training/));
  await screen.findByLabelText("Checkpoint name");
  expect(location.hash).toBe("#training");
  fireEvent.click(screen.getByRole("button", { name: "Evaluation" }));
  await screen.findByText("No completed training runs in this output root.");
  fireEvent.click(screen.getByRole("button", { name: "Training" }));
  const group = await screen.findByLabelText("Experiment");
  expect((group as HTMLInputElement).value).toBe("");
  expect(screen.getByText("Save draft").matches(":disabled")).toBe(true);
  fireEvent.change(group, { target: { value: "mbpp-parameter-efficiency" } });
  const run = screen.getByLabelText("Run name");
  expect((run as HTMLInputElement).value).toBe("SFT · Spectrum 25% · Seed 42");
  const input = await screen.findByLabelText("Checkpoint name");
  expect(input.getAttribute("placeholder")).toBe(
    "qwen3-0.6b-mbpp-sft-spectrum25",
  );
  fireEvent.click(screen.getByText("Next: Data"));
  expect(screen.getByText(/Grouped by task_id/)).toBeTruthy();
  const validation = screen.getByLabelText(/Validation %/);
  fireEvent.change(validation, { target: { value: "0" } });
  fireEvent.blur(validation);
  expect(screen.getByText(/No validation split/)).toBeTruthy();
  expect(
    YAML.parse(
      (screen.getByLabelText("Experiment YAML") as HTMLTextAreaElement).value,
    ).training.eval_steps,
  ).toBeNull();
  fireEvent.change(validation, { target: { value: "10" } });
  fireEvent.blur(validation);
  fireEvent.click(screen.getByText("Next: Training"));
  fireEvent.change(screen.getByLabelText("Seed"), { target: { value: "123" } });
  expect((run as HTMLInputElement).value).toBe("SFT · Spectrum 25% · Seed 123");
  fireEvent.change(run, { target: { value: "My trial" } });
  fireEvent.change(screen.getByLabelText("Seed"), { target: { value: "42" } });
  expect((run as HTMLInputElement).value).toBe("My trial");
  fireEvent.click(screen.getByText("Use suggested name"));
  fireEvent.change(input, { target: { value: "Small model" } });
  fireEvent.change(screen.getByLabelText("Optimizer"), {
    target: { value: "adafactor" },
  });
  fireEvent.click(screen.getByText("Next: Compute"));
  const provider = screen.getByRole("button", { name: "Hugging Face Jobs" });
  vi.spyOn(window, "confirm").mockReturnValueOnce(false);
  fireEvent.click(provider);
  expect(screen.getByLabelText("Local device")).toBeTruthy();
  expect(screen.queryByText("Refresh GPUs")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Hugging Face Jobs" }));
  await screen.findByText("Refresh GPUs");
  expect(screen.getAllByText("Save draft")).toHaveLength(1);
  expect(screen.getByDisplayValue("Small model")).toBeTruthy();
  await screen.findByText(/Course evaluation unavailable/);
  expect(
    screen.getByText("Review training cost").hasAttribute("disabled"),
  ).toBe(true);
  vi.spyOn(window, "confirm").mockReturnValueOnce(false);
  fireEvent.click(screen.getByText("Qwen/Qwen3-1.7B · main"));
  expect(screen.getByText(/Inspect selection/)).toBeTruthy();
  fireEvent.click(screen.getByText("Use existing"));
  fireEvent.click(screen.getByText("Refresh repositories"));
  expect(
    (await screen.findByText("tester/occupied")).hasAttribute("disabled"),
  ).toBe(true);
  fireEvent.click(screen.getByText("tester/empty"));
  fireEvent.click(screen.getByText("Check access"));
  await screen.findByText(/Private, empty and writable/);
  expect(
    screen.getByText("Review training cost").hasAttribute("disabled"),
  ).toBe(false);
  const output =
    screen.getByText("Export remote YAML").getAttribute("href") ?? "";
  const snapshot = YAML.parse(
    decodeURIComponent(output.slice(output.indexOf(",") + 1)),
  );
  expect(snapshot.experiment.run_name).toBe("SFT · Spectrum 25% · Seed 42");
  expect(snapshot.artifacts.checkpoint_name).toBe("Small model");
  fireEvent.click(screen.getByText("Save draft"));
  await screen.findByText("Saved version 1");
  fireEvent.change(input, { target: { value: "Edited" } });
  expect(screen.getByText("Unsaved changes")).toBeTruthy();
  fireEvent.change(input, { target: { value: "Small model" } });
  expect(screen.getByText("Saved version 1")).toBeTruthy();
  expect(records[0]).toMatchObject({
    profile: "quick",
    recipe: {
      experiment: { name: "mbpp-parameter-efficiency", run_name: null },
      model: { name: s.model, revision: s.revision },
      training: { optimizer: "adafactor", selection: { id: s.id } },
      evaluation: null,
      execution: { provider: "huggingface" },
    },
  });
  fireEvent.click(screen.getByRole("button", { name: "Experiments" }));
  fireEvent.click(await screen.findByText("Restore"));
  expect(await screen.findByDisplayValue("Small model")).toBeTruthy();
  expect(screen.getAllByText("Save draft")).toHaveLength(1);
  expect(screen.getByDisplayValue("SFT · Spectrum 25% · Seed 42")).toBeTruthy();
  expect(screen.getByDisplayValue("mbpp-parameter-efficiency")).toBeTruthy();
  HTMLDialogElement.prototype.showModal = function () {
    this.open = true;
  };
  HTMLDialogElement.prototype.close = function () {
    this.open = false;
  };
  const start = () =>
    fireEvent.click(
      within(
        screen.getByRole("navigation", { name: "Workspace navigation" }),
      ).getByRole("button", { name: "New Run" }),
    );
  const yaml = screen.getByLabelText("Experiment YAML");
  fireEvent.change(yaml, { target: { value: "unfinished: [" } });
  start();
  const next = () => fireEvent.click(screen.getByText("Continue →"));
  const groupName = () =>
    fireEvent.change(
      screen.getByPlaceholderText("Select existing or type a new name"),
      { target: { value: "Other study" } },
    );
  groupName();
  next();
  fireEvent.click(await screen.findByText("Keep editing"));
  expect(screen.getByDisplayValue("unfinished: [")).toBeTruthy();
  start();
  groupName();
  next();
  fireEvent.click(await screen.findByText("Discard edits and continue"));
  expect(await screen.findByDisplayValue("Other study")).toBeTruthy();
  start();
  fireEvent.click(screen.getByText("Load saved draft"));
  fireEvent.change(await screen.findByLabelText("Saved draft"), {
    target: { value: "d".repeat(32) },
  });
  next();
  fireEvent.click(await screen.findByText("Discard edits and continue"));
  expect(await screen.findByDisplayValue("Small model")).toBeTruthy();
  expect(screen.getByText("Saved version 1")).toBeTruthy();
  expect(records).toHaveLength(1);
  expect(unexpected).not.toHaveBeenCalled();
});
it("keeps newer edits unsaved during a slow save and rejects duplicate clicks", async () => {
  const slow = deferred();
  const send = vi.fn(() => slow.promise);
  vi.stubGlobal("fetch", send);
  const save = vi.fn();
  const props = {
    save,
    token: "token",
    invalid: false,
    profile: "quick",
    config,
    item: undefined,
  };
  const view = render(<DraftBar {...props} />);
  const button = screen.getByText("Save draft");
  fireEvent.click(button);
  fireEvent.click(button);
  expect(send).toHaveBeenCalledOnce();
  view.rerender(<DraftBar {...props} profile="development" />);
  const result = {
    recipe: config,
    profile: "quick" as const,
    generation: 3,
    id: "a".repeat(32),
  };
  await act(async () => slow.resolve(Response.json(result)));
  await waitFor(() => expect(save).toHaveBeenCalledOnce());
  view.rerender(<DraftBar {...props} item={result} profile="development" />);
  expect(screen.getByText("Unsaved changes")).toBeTruthy();
  view.rerender(<DraftBar {...props} item={result} />);
  expect(screen.getByText("Saved version 3")).toBeTruthy();
});
it("renders pinned review values, returns to the requested field group and rejects malformed selection counts", () => {
  const edit = vi.fn();
  const resolved = {
    ...config,
    model: { name: "reviewed", revision: "d".repeat(40) },
    training: { ...config.training, selection: { strategy: "full" } },
  };
  render(<ReviewStep config={resolved} edit={edit} />);
  expect(screen.getByText("reviewed · " + "d".repeat(40))).toBeTruthy();
  fireEvent.click(screen.getByText("Edit Data"));
  expect(edit).toHaveBeenCalledWith("Data");
  expect(
    selection.safeParse({
      strategy: "saved",
      policy: { strategy: "random" },
      id: "a".repeat(64),
      trainable: 10,
      total: 2,
    }).success,
  ).toBe(false);
});
it("dispatches the approved local snapshot once on immediate repeated confirmation", async () => {
  const send = vi
    .fn()
    .mockResolvedValueOnce(Response.json(config))
    .mockResolvedValueOnce(
      Response.json({
        path: "local",
        free: 1,
        warning: "",
        effective: {
          version: 1,
          profile: "quick",
          train_groups: 16,
          validation_groups: 8,
          max_steps: 10,
          eval_steps: 2,
          attempts: 1,
        },
      }),
    );
  vi.stubGlobal("fetch", send);
  const open = vi.fn();
  const hook = renderHook(() => useExperimentSubmission("test", open));
  await act(() => hook.result.current.check("run", config, "quick"));
  const key = hook.result.current.review?.key;
  expect(key).toBeTruthy();
  send.mockResolvedValueOnce(Response.json({ id: key }));
  await act(async () => {
    await Promise.all([
      hook.result.current.start(),
      hook.result.current.start(),
    ]);
  });
  expect(send).toHaveBeenCalledTimes(3);
  expect(open).toHaveBeenCalledWith(key);
  expect(JSON.parse(send.mock.calls[2]![1].body)).toMatchObject({
    key,
    recipe: config,
  });
});
it("keeps a manual label even when it matches an old suggestion", () => {
  const fresh = freshRecipe(config);
  expect(fresh.experiment.name).toBe("");
  expect(config.experiment.name).toBe("mbpp-full-sft");
  const label = suggestedRunName(config);
  expect(label).toBe("SFT · Full · Seed 42");
  fresh.experiment.run_name = label;
  fresh.experiment.seed = 123;
  fresh.artifacts.checkpoint_name = "stable";
  expect(trainingSnapshot(fresh).experiment.run_name).toBe(label);
  fresh.experiment.run_name = null;
  expect(trainingSnapshot(fresh).experiment.run_name).toBe(
    "SFT · Full · Seed 123",
  );
  expect(trainingSnapshot(fresh).artifacts.checkpoint_name).toBe("stable");
  expect(fresh.experiment.run_name).toBeNull();
});
it.each([
  ["random", "Random control"],
  ["custom", "Custom"],
  ["block_range", "Block range"],
  ["full", "Full"],
  ["spectrum", null],
  ["unknown", null],
])("names the %s policy without assuming full weights", (strategy, label) => {
  const r = freshRecipe(config);
  r.training.selection = {
    strategy: "saved",
    policy: { strategy },
    model: "m",
    revision: "r",
    names: ["w"],
    id: "id",
    shapes: { w: [1] },
    total: 1,
    trainable: 1,
    mask: "m",
  };
  expect(suggestedRunName(r)).toBe(
    label ? "SFT · " + label + " · Seed 42" : null,
  );
});
